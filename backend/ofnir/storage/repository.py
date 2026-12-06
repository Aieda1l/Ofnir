"""Append-only SQLite WAL+FTS5 repository for Ofnir data, PIT queries, and thesis checkpoints."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from ofnir.storage.db import get_connection, init_db
from ofnir.storage.models import (
    CacheRecord,
    CatalystOutcomeRecord,
    CorporateAction,
    DossierRunRecord,
    FilingChunk,
    FilingMetadata,
    FinancialFact,
    InsiderTransaction,
    MacroObservation,
    PaperPortfolioSnapshot,
    PaperTradeRecord,
    PortfolioHolding,
    PriceBar,
    SecurityMasterRecord,
    ThesisCheckpoint,
    ThesisCheckpointCreate,
    ValidationExperimentRecord,
)


def _to_iso_utc(value: datetime) -> str:
    dt = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    return dt.isoformat(timespec="microseconds")


def _from_iso_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _is_fts5_syntax_error(exc: sqlite3.OperationalError) -> bool:
    message = str(exc).lower()
    return any(
        marker in message
        for marker in ("fts5", "no such column", "unterminated", "malformed match")
    )


class StorageRepository:
    """SQLite-backed append-only cache, point-in-time facts, and thesis store."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        conn = init_db(self.db_path)
        conn.close()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = get_connection(self.db_path)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _insert_cache_record_in_tx(self, conn: sqlite3.Connection, record: CacheRecord) -> str:
        conn.execute(
            """
            INSERT INTO cache_records (
                id, ticker, provider, record_type, endpoint_or_accession,
                as_of_date, filed_at, retrieved_at, ttl_seconds,
                content_hash, raw_json, summary_text, status, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.id,
                record.ticker,
                record.provider,
                record.record_type,
                record.endpoint_or_accession,
                record.as_of_date,
                record.filed_at,
                _to_iso_utc(record.retrieved_at),
                record.ttl_seconds,
                record.content_hash,
                json.dumps(record.raw_json, sort_keys=True),
                record.summary_text,
                record.status,
                record.error_message,
            ),
        )
        return record.id

    def append_cache_record(self, record: CacheRecord) -> str:
        with self._connect() as conn:
            return self._insert_cache_record_in_tx(conn, record)

    def _row_to_cache_record(self, row: sqlite3.Row) -> CacheRecord:
        return CacheRecord(
            id=row["id"],
            ticker=row["ticker"],
            provider=row["provider"],
            record_type=row["record_type"],
            endpoint_or_accession=row["endpoint_or_accession"],
            as_of_date=row["as_of_date"],
            filed_at=row["filed_at"],
            retrieved_at=_from_iso_utc(row["retrieved_at"]),
            ttl_seconds=row["ttl_seconds"],
            content_hash=row["content_hash"],
            raw_json=json.loads(row["raw_json"]),
            summary_text=row["summary_text"],
            status=row["status"],
            error_message=row["error_message"],
        )

    def get_latest_fresh_cache(
        self,
        ticker: str,
        provider: str,
        record_type: str,
        now_utc: datetime | None = None,
    ) -> CacheRecord | None:
        reference_now = datetime.now(UTC) if now_utc is None else now_utc
        if reference_now.tzinfo is None:
            reference_now = reference_now.replace(tzinfo=UTC)
        else:
            reference_now = reference_now.astimezone(UTC)

        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM cache_records
                WHERE ticker = ? AND provider = ? AND record_type = ? AND status = 'complete'
                ORDER BY retrieved_at DESC, rowid DESC
                LIMIT 1
                """,
                (ticker.strip().upper(), provider, record_type),
            ).fetchone()

        if row is None:
            return None
        record = self._row_to_cache_record(row)
        if record.retrieved_at + timedelta(seconds=record.ttl_seconds) >= reference_now:
            return record
        return None

    def get_latest_cache_any_age(
        self,
        ticker: str,
        provider: str,
        record_type: str,
    ) -> CacheRecord | None:
        """Return the most recent completed cache record regardless of TTL expiry."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM cache_records
                WHERE ticker = ? AND provider = ? AND record_type = ? AND status = 'complete'
                ORDER BY retrieved_at DESC, rowid DESC
                LIMIT 1
                """,
                (ticker.strip().upper(), provider, record_type),
            ).fetchone()
        return None if row is None else self._row_to_cache_record(row)

    def get_cache_record(self, cache_record_id: str) -> CacheRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM cache_records WHERE id = ?",
                (cache_record_id,),
            ).fetchone()
        return None if row is None else self._row_to_cache_record(row)

    def _insert_filings_in_tx(self, conn: sqlite3.Connection, filings: list[FilingMetadata]) -> int:
        if not filings:
            return 0
        conn.executemany(
            """
            INSERT OR IGNORE INTO filings (
                accession_no, ticker, cik, form_type, filed_at, accepted_at,
                report_date, primary_document, is_amendment, items_json,
                description, cache_record_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    filing.accession_no,
                    filing.ticker,
                    filing.cik,
                    filing.form_type,
                    filing.filed_at,
                    filing.accepted_at,
                    filing.report_date,
                    filing.primary_document,
                    1 if filing.is_amendment else 0,
                    json.dumps(filing.items),
                    filing.description,
                    filing.cache_record_id,
                )
                for filing in filings
            ],
        )
        return len(filings)

    def _insert_filing_chunks_in_tx(
        self, conn: sqlite3.Connection, chunks: list[FilingChunk]
    ) -> int:
        if not chunks:
            return 0
        conn.executemany(
            """
            INSERT INTO filing_chunks (
                cache_record_id, ticker, form_type, section_title,
                filed_at, chunk_index, content, accession_no
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    chunk.cache_record_id,
                    chunk.ticker,
                    chunk.form_type,
                    chunk.section_title,
                    chunk.filed_at,
                    chunk.chunk_index,
                    chunk.content,
                    chunk.accession_no,
                )
                for chunk in chunks
            ],
        )
        return len(chunks)

    def _insert_insider_txns_in_tx(
        self, conn: sqlite3.Connection, transactions: list[InsiderTransaction]
    ) -> int:
        if not transactions:
            return 0
        conn.executemany(
            """
            INSERT OR IGNORE INTO insider_transactions (
                ticker, accession_no, filed_at, transaction_date, insider_name,
                insider_title, is_officer, is_director, is_ten_percent_owner,
                transaction_code, shares, price_per_share, shares_owned_after,
                is_direct, cache_record_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    txn.ticker,
                    txn.accession_no,
                    txn.filed_at,
                    txn.transaction_date,
                    txn.insider_name,
                    txn.insider_title,
                    1 if txn.is_officer else 0,
                    1 if txn.is_director else 0,
                    1 if txn.is_ten_percent_owner else 0,
                    txn.transaction_code,
                    txn.shares,
                    txn.price_per_share,
                    txn.shares_owned_after,
                    1 if txn.is_direct else 0,
                    txn.cache_record_id,
                )
                for txn in transactions
            ],
        )
        return len(transactions)

    def commit_filings_snapshot(
        self,
        record: CacheRecord,
        filings: list[FilingMetadata],
        chunks: list[FilingChunk],
        insider_transactions: list[InsiderTransaction] | None = None,
    ) -> str:
        """Atomically persist cache record, filing catalog, chunks, and Form 4 rows."""
        with self._connect() as conn:
            self._insert_cache_record_in_tx(conn, record)
            stamped_filings = [
                item.model_copy(update={"cache_record_id": record.id}) for item in filings
            ]
            stamped_chunks = [
                item.model_copy(update={"cache_record_id": record.id}) for item in chunks
            ]
            stamped_txns = [
                item.model_copy(update={"cache_record_id": record.id})
                for item in (insider_transactions or [])
            ]
            self._insert_filings_in_tx(conn, stamped_filings)
            self._insert_filing_chunks_in_tx(conn, stamped_chunks)
            self._insert_insider_txns_in_tx(conn, stamped_txns)
        return record.id

    def insert_filing_chunks(self, chunks: list[FilingChunk]) -> int:
        if not chunks:
            return 0
        with self._connect() as conn:
            return self._insert_filing_chunks_in_tx(conn, chunks)

    def get_filings(
        self,
        ticker: str,
        form_types: list[str] | None = None,
        as_of_date: str | None = None,
    ) -> list[FilingMetadata]:
        normalized_ticker = ticker.strip().upper()
        clauses = ["ticker = ?"]
        params: list[Any] = [normalized_ticker]
        if as_of_date is not None:
            clauses.append("filed_at <= ?")
            params.append(as_of_date)
        if form_types:
            normalized_forms = [form.strip().upper() for form in form_types if form.strip()]
            if normalized_forms:
                placeholders = ", ".join("?" for _ in normalized_forms)
                clauses.append(f"form_type IN ({placeholders})")
                params.extend(normalized_forms)
        where_sql = " AND ".join(clauses)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM filings
                WHERE {where_sql}
                ORDER BY filed_at DESC, accession_no DESC
                """,
                params,
            ).fetchall()
        return [
            FilingMetadata(
                accession_no=row["accession_no"],
                ticker=row["ticker"],
                cik=row["cik"],
                form_type=row["form_type"],
                filed_at=row["filed_at"],
                accepted_at=row["accepted_at"],
                report_date=row["report_date"],
                primary_document=row["primary_document"],
                is_amendment=bool(row["is_amendment"]),
                items=json.loads(row["items_json"]),
                description=row["description"],
                cache_record_id=row["cache_record_id"],
            )
            for row in rows
        ]

    def get_insider_transactions(
        self,
        ticker: str,
        as_of_date: str | None = None,
    ) -> list[InsiderTransaction]:
        normalized_ticker = ticker.strip().upper()
        clauses = ["ticker = ?"]
        params: list[Any] = [normalized_ticker]
        if as_of_date is not None:
            clauses.append("filed_at <= ?")
            params.append(as_of_date)
        where_sql = " AND ".join(clauses)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM insider_transactions
                WHERE {where_sql}
                ORDER BY transaction_date DESC, filed_at DESC
                """,
                params,
            ).fetchall()
        return [
            InsiderTransaction(
                ticker=row["ticker"],
                accession_no=row["accession_no"],
                filed_at=row["filed_at"],
                transaction_date=row["transaction_date"],
                insider_name=row["insider_name"],
                insider_title=row["insider_title"],
                is_officer=bool(row["is_officer"]),
                is_director=bool(row["is_director"]),
                is_ten_percent_owner=bool(row["is_ten_percent_owner"]),
                transaction_code=row["transaction_code"],
                shares=row["shares"],
                price_per_share=row["price_per_share"],
                shares_owned_after=row["shares_owned_after"],
                is_direct=bool(row["is_direct"]),
                cache_record_id=row["cache_record_id"],
            )
            for row in rows
        ]

    def search_filing_chunks(
        self,
        ticker: str,
        query: str,
        limit: int = 10,
        as_of_date: str | None = None,
    ) -> list[dict[str, Any]]:
        cleaned_query = query.strip()
        if not cleaned_query or limit <= 0:
            return []
        normalized_ticker = ticker.strip().upper()
        pit_clause = " AND fc.filed_at <= ?" if as_of_date is not None else ""
        sql = f"""
            SELECT
                fc.id,
                fc.cache_record_id,
                fc.ticker,
                fc.form_type,
                fc.section_title,
                fc.filed_at,
                fc.chunk_index,
                fc.content,
                fc.accession_no,
                snippet(filing_chunks_fts, 2, '<mark>', '</mark>', '...', 24) AS snippet,
                bm25(filing_chunks_fts) AS rank
            FROM filing_chunks_fts
            JOIN filing_chunks AS fc ON fc.id = filing_chunks_fts.rowid
            WHERE fc.ticker = ? AND filing_chunks_fts MATCH ?{pit_clause}
            ORDER BY bm25(filing_chunks_fts)
            LIMIT ?
        """

        def _params(match_expr: str) -> tuple[Any, ...]:
            if as_of_date is not None:
                return (normalized_ticker, match_expr, as_of_date, limit)
            return (normalized_ticker, match_expr, limit)

        with self._connect() as conn:
            try:
                rows = conn.execute(sql, _params(cleaned_query)).fetchall()
            except sqlite3.OperationalError as exc:
                if not _is_fts5_syntax_error(exc):
                    raise
                escaped = '"' + cleaned_query.replace('"', '""') + '"'
                rows = conn.execute(sql, _params(escaped)).fetchall()

        return [dict(row) for row in rows]

    def get_chunks_by_cache_record(self, cache_record_id: str) -> list[FilingChunk]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM filing_chunks
                WHERE cache_record_id = ?
                ORDER BY chunk_index ASC
                """,
                (cache_record_id,),
            ).fetchall()
        return [
            FilingChunk(
                id=row["id"],
                cache_record_id=row["cache_record_id"],
                ticker=row["ticker"],
                form_type=row["form_type"],
                section_title=row["section_title"],
                filed_at=row["filed_at"],
                chunk_index=row["chunk_index"],
                content=row["content"],
                accession_no=row["accession_no"],
            )
            for row in rows
        ]

    def _insert_financial_facts_in_tx(
        self, conn: sqlite3.Connection, facts: list[FinancialFact]
    ) -> int:
        if not facts:
            return 0
        conn.executemany(
            """
            INSERT OR IGNORE INTO financial_facts (
                ticker, metric, fiscal_year, fiscal_period, period_end,
                filed_at, accession_no, value, unit, cache_record_id,
                period_start, duration_days, form_type, xbrl_tag, is_derived, currency
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    fact.ticker,
                    fact.metric,
                    fact.fiscal_year,
                    fact.fiscal_period,
                    fact.period_end,
                    fact.filed_at,
                    fact.accession_no,
                    fact.value,
                    fact.unit,
                    fact.cache_record_id,
                    fact.period_start,
                    fact.duration_days,
                    fact.form_type,
                    fact.xbrl_tag,
                    1 if fact.is_derived else 0,
                    fact.currency,
                )
                for fact in facts
            ],
        )
        return len(facts)

    def commit_fundamentals_snapshot(self, record: CacheRecord, facts: list[FinancialFact]) -> str:
        """Atomically persist cache record and immutable point-in-time financial facts."""
        with self._connect() as conn:
            self._insert_cache_record_in_tx(conn, record)
            stamped_facts = [
                fact.model_copy(update={"cache_record_id": record.id}) for fact in facts
            ]
            self._insert_financial_facts_in_tx(conn, stamped_facts)
        return record.id

    def upsert_financial_facts(self, facts: list[FinancialFact]) -> int:
        """Append immutable point-in-time financial facts without overwriting existing filings."""
        if not facts:
            return 0
        with self._connect() as conn:
            return self._insert_financial_facts_in_tx(conn, facts)

    def _row_to_financial_fact(self, row: sqlite3.Row) -> FinancialFact:
        return FinancialFact(
            ticker=row["ticker"],
            metric=row["metric"],
            fiscal_year=row["fiscal_year"],
            fiscal_period=row["fiscal_period"],
            period_end=row["period_end"],
            filed_at=row["filed_at"],
            accession_no=row["accession_no"],
            value=row["value"],
            unit=row["unit"],
            cache_record_id=row["cache_record_id"],
            period_start=row["period_start"],
            duration_days=row["duration_days"],
            form_type=row["form_type"],
            xbrl_tag=row["xbrl_tag"],
            is_derived=bool(row["is_derived"]),
            currency=row["currency"],
        )

    def get_financial_facts(
        self,
        ticker: str,
        as_of_date: str | None = None,
        deduplicate_latest: bool = False,
    ) -> list[FinancialFact]:
        normalized_ticker = ticker.strip().upper()
        clauses = ["ticker = ?"]
        params: list[Any] = [normalized_ticker]
        if as_of_date is not None:
            clauses.append("filed_at <= ?")
            params.append(as_of_date)
        where_sql = " AND ".join(clauses)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM financial_facts
                WHERE {where_sql}
                ORDER BY fiscal_year ASC, fiscal_period ASC, filed_at ASC, accession_no ASC
                """,
                params,
            ).fetchall()
        facts = [self._row_to_financial_fact(row) for row in rows]
        if not deduplicate_latest:
            return facts
        latest_by_period: dict[tuple[str, int, str], FinancialFact] = {}
        for fact in facts:
            latest_by_period[(fact.metric, fact.fiscal_year, fact.fiscal_period)] = fact
        resolved = list(latest_by_period.values())
        resolved.sort(key=lambda item: (item.fiscal_year, item.fiscal_period, item.metric))
        return resolved

    def _upsert_price_bars_in_tx(
        self,
        conn: sqlite3.Connection,
        bars: list[PriceBar],
        replace_ticker: str | None = None,
    ) -> int:
        if replace_ticker is not None:
            conn.execute(
                "DELETE FROM price_bars WHERE ticker = ?",
                (replace_ticker.strip().upper(),),
            )
        if not bars:
            return 0
        conn.executemany(
            """
            INSERT INTO price_bars (
                ticker, trade_date, open, high, low, close, adj_close, volume,
                cache_record_id, split_factor, div_cash, adj_open, adj_high, adj_low, adj_volume
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (ticker, trade_date)
            DO UPDATE SET
                open = excluded.open,
                high = excluded.high,
                low = excluded.low,
                close = excluded.close,
                adj_close = excluded.adj_close,
                volume = excluded.volume,
                cache_record_id = excluded.cache_record_id,
                split_factor = excluded.split_factor,
                div_cash = excluded.div_cash,
                adj_open = excluded.adj_open,
                adj_high = excluded.adj_high,
                adj_low = excluded.adj_low,
                adj_volume = excluded.adj_volume
            """,
            [
                (
                    bar.ticker,
                    bar.trade_date,
                    bar.open,
                    bar.high,
                    bar.low,
                    bar.close,
                    bar.adj_close,
                    bar.volume,
                    bar.cache_record_id,
                    bar.split_factor,
                    bar.div_cash,
                    bar.adj_open,
                    bar.adj_high,
                    bar.adj_low,
                    bar.adj_volume,
                )
                for bar in bars
            ],
        )
        return len(bars)

    def _upsert_corporate_actions_in_tx(
        self, conn: sqlite3.Connection, actions: list[CorporateAction]
    ) -> int:
        if not actions:
            return 0
        conn.executemany(
            """
            INSERT INTO corporate_actions (
                ticker, ex_date, action_type, ratio_or_amount, details_json, cache_record_id
            ) VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT (ticker, ex_date, action_type)
            DO UPDATE SET
                ratio_or_amount = excluded.ratio_or_amount,
                details_json = excluded.details_json,
                cache_record_id = excluded.cache_record_id
            """,
            [
                (
                    action.ticker,
                    action.ex_date,
                    action.action_type,
                    action.ratio_or_amount,
                    json.dumps(action.details, sort_keys=True),
                    action.cache_record_id,
                )
                for action in actions
            ],
        )
        return len(actions)

    def commit_prices_snapshot(
        self,
        record: CacheRecord,
        bars: list[PriceBar],
        corporate_actions: list[CorporateAction] | None = None,
        replace_existing: bool = False,
    ) -> str:
        """Atomically persist price cache record, bars, and corporate actions."""
        with self._connect() as conn:
            self._insert_cache_record_in_tx(conn, record)
            stamped_bars = [bar.model_copy(update={"cache_record_id": record.id}) for bar in bars]
            stamped_actions = [
                action.model_copy(update={"cache_record_id": record.id})
                for action in (corporate_actions or [])
            ]
            replace_target = record.ticker if replace_existing else None
            self._upsert_price_bars_in_tx(conn, stamped_bars, replace_ticker=replace_target)
            self._upsert_corporate_actions_in_tx(conn, stamped_actions)
        return record.id

    def upsert_price_bars(self, bars: list[PriceBar]) -> int:
        if not bars:
            return 0
        with self._connect() as conn:
            return self._upsert_price_bars_in_tx(conn, bars)

    def get_price_bars(
        self,
        ticker: str,
        as_of_date: str | None = None,
        start_date: str | None = None,
    ) -> list[PriceBar]:
        normalized_ticker = ticker.strip().upper()
        clauses = ["ticker = ?"]
        params: list[Any] = [normalized_ticker]
        if start_date is not None:
            clauses.append("trade_date >= ?")
            params.append(start_date)
        if as_of_date is not None:
            clauses.append("trade_date <= ?")
            params.append(as_of_date)
        where_sql = " AND ".join(clauses)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM price_bars
                WHERE {where_sql}
                ORDER BY trade_date ASC
                """,
                params,
            ).fetchall()
        return [PriceBar(**dict(row)) for row in rows]

    def get_corporate_actions(
        self,
        ticker: str,
        as_of_date: str | None = None,
    ) -> list[CorporateAction]:
        normalized_ticker = ticker.strip().upper()
        clauses = ["ticker = ?"]
        params: list[Any] = [normalized_ticker]
        if as_of_date is not None:
            clauses.append("ex_date <= ?")
            params.append(as_of_date)
        where_sql = " AND ".join(clauses)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM corporate_actions
                WHERE {where_sql}
                ORDER BY ex_date DESC, action_type ASC
                """,
                params,
            ).fetchall()
        return [
            CorporateAction(
                ticker=row["ticker"],
                ex_date=row["ex_date"],
                action_type=row["action_type"],
                ratio_or_amount=row["ratio_or_amount"],
                details=json.loads(row["details_json"]),
                cache_record_id=row["cache_record_id"],
            )
            for row in rows
        ]

    def _insert_macro_observations_in_tx(
        self, conn: sqlite3.Connection, observations: list[MacroObservation]
    ) -> int:
        if not observations:
            return 0
        conn.executemany(
            """
            INSERT OR IGNORE INTO macro_observations (
                series_id, obs_date, realtime_start, value, cache_record_id, realtime_end
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    item.series_id,
                    item.obs_date,
                    item.realtime_start,
                    item.value,
                    item.cache_record_id,
                    item.realtime_end,
                )
                for item in observations
            ],
        )
        return len(observations)

    def commit_macro_snapshot(
        self, record: CacheRecord, observations: list[MacroObservation]
    ) -> str:
        """Atomically persist macro cache record and immutable ALFRED vintage rows."""
        with self._connect() as conn:
            self._insert_cache_record_in_tx(conn, record)
            stamped_obs = [
                obs.model_copy(update={"cache_record_id": record.id}) for obs in observations
            ]
            self._insert_macro_observations_in_tx(conn, stamped_obs)
        return record.id

    def upsert_macro_observations(self, obs: list[MacroObservation]) -> int:
        if not obs:
            return 0
        with self._connect() as conn:
            return self._insert_macro_observations_in_tx(conn, obs)

    def get_macro_observations(
        self,
        series_id: str,
        as_of_date: str | None = None,
        latest_vintage_only: bool = False,
    ) -> list[MacroObservation]:
        normalized_series = series_id.strip().upper()
        clauses = ["series_id = ?"]
        params: list[Any] = [normalized_series]
        if as_of_date is not None:
            clauses.append("obs_date <= ?")
            clauses.append("realtime_start <= ?")
            params.extend([as_of_date, as_of_date])
        where_sql = " AND ".join(clauses)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT * FROM macro_observations
                WHERE {where_sql}
                ORDER BY obs_date ASC, realtime_start ASC
                """,
                params,
            ).fetchall()
        observations = [MacroObservation(**dict(row)) for row in rows]
        if not latest_vintage_only:
            return observations
        latest_by_obs_date: dict[str, MacroObservation] = {}
        for item in observations:
            latest_by_obs_date[item.obs_date] = item
        return [latest_by_obs_date[key] for key in sorted(latest_by_obs_date)]

    def upsert_security_master(self, records: list[SecurityMasterRecord]) -> int:
        if not records:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO security_master (
                    ticker, cik, company_name, sector, industry, business_model,
                    exchange, status, delisted_date, fiscal_year_end_mmdd, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (ticker)
                DO UPDATE SET
                    cik = CASE
                        WHEN excluded.cik != '' THEN excluded.cik
                        ELSE security_master.cik
                    END,
                    company_name = CASE
                        WHEN excluded.company_name != '' THEN excluded.company_name
                        ELSE security_master.company_name
                    END,
                    sector = CASE
                        WHEN excluded.sector != 'Unknown' THEN excluded.sector
                        ELSE security_master.sector
                    END,
                    industry = CASE
                        WHEN excluded.industry != 'Unknown' THEN excluded.industry
                        ELSE security_master.industry
                    END,
                    business_model = excluded.business_model,
                    exchange = excluded.exchange,
                    status = excluded.status,
                    delisted_date = excluded.delisted_date,
                    fiscal_year_end_mmdd = COALESCE(
                        excluded.fiscal_year_end_mmdd,
                        security_master.fiscal_year_end_mmdd
                    ),
                    updated_at = excluded.updated_at
                """,
                [
                    (
                        rec.ticker,
                        rec.cik,
                        rec.company_name,
                        rec.sector,
                        rec.industry,
                        rec.business_model,
                        rec.exchange,
                        rec.status,
                        rec.delisted_date,
                        rec.fiscal_year_end_mmdd,
                        _to_iso_utc(rec.updated_at),
                    )
                    for rec in records
                ],
            )
        return len(records)

    def get_security_master(self, ticker: str) -> SecurityMasterRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM security_master WHERE ticker = ?",
                (ticker.strip().upper(),),
            ).fetchone()
        if row is None:
            return None
        return SecurityMasterRecord(
            ticker=row["ticker"],
            cik=row["cik"],
            company_name=row["company_name"],
            sector=row["sector"],
            industry=row["industry"],
            business_model=row["business_model"],
            exchange=row["exchange"],
            status=row["status"],
            delisted_date=row["delisted_date"],
            fiscal_year_end_mmdd=row["fiscal_year_end_mmdd"],
            updated_at=_from_iso_utc(row["updated_at"]),
        )

    def list_security_master(self, active_only: bool = False) -> list[SecurityMasterRecord]:
        where_sql = "WHERE status = 'active'" if active_only else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM security_master {where_sql} ORDER BY ticker ASC"
            ).fetchall()
        return [
            SecurityMasterRecord(
                ticker=row["ticker"],
                cik=row["cik"],
                company_name=row["company_name"],
                sector=row["sector"],
                industry=row["industry"],
                business_model=row["business_model"],
                exchange=row["exchange"],
                status=row["status"],
                delisted_date=row["delisted_date"],
                fiscal_year_end_mmdd=row["fiscal_year_end_mmdd"],
                updated_at=_from_iso_utc(row["updated_at"]),
            )
            for row in rows
        ]

    def _row_to_dossier_run(self, row: sqlite3.Row) -> DossierRunRecord:
        return DossierRunRecord(
            run_id=row["run_id"],
            ticker=row["ticker"],
            created_at=_from_iso_utc(row["created_at"]),
            quant_json=json.loads(row["quant_json"]),
            risk_json=json.loads(row["risk_json"]),
            qualitative_json=json.loads(row["qualitative_json"]),
            data_freshness_json=json.loads(row["data_freshness_json"]),
            is_placeholder_fixture=bool(row["is_placeholder_fixture"]),
        )

    def save_dossier_run(self, run: DossierRunRecord) -> str:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO dossier_runs (
                    run_id, ticker, created_at, quant_json, risk_json,
                    qualitative_json, data_freshness_json, is_placeholder_fixture
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.ticker,
                    _to_iso_utc(run.created_at),
                    json.dumps(run.quant_json, sort_keys=True),
                    json.dumps(run.risk_json, sort_keys=True),
                    json.dumps(run.qualitative_json, sort_keys=True),
                    json.dumps(run.data_freshness_json, sort_keys=True),
                    1 if run.is_placeholder_fixture else 0,
                ),
            )
        return run.run_id

    def get_latest_dossier_run(self, ticker: str) -> DossierRunRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM dossier_runs
                WHERE ticker = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT 1
                """,
                (ticker.strip().upper(),),
            ).fetchone()
        return None if row is None else self._row_to_dossier_run(row)

    def list_watchlist_runs(self) -> list[DossierRunRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    run_id, ticker, created_at, quant_json, risk_json,
                    qualitative_json, data_freshness_json, is_placeholder_fixture
                FROM (
                    SELECT
                        *,
                        ROW_NUMBER() OVER (
                            PARTITION BY ticker
                            ORDER BY created_at DESC, rowid DESC
                        ) AS rn
                    FROM dossier_runs
                )
                WHERE rn = 1
                ORDER BY created_at DESC
                """
            ).fetchall()
        return [self._row_to_dossier_run(row) for row in rows]

    def create_thesis_checkpoint(self, thesis: ThesisCheckpointCreate) -> ThesisCheckpoint:
        normalized_ticker = thesis.ticker.strip().upper()
        with self._connect() as conn:
            row = conn.execute(
                (
                    "SELECT COALESCE(MAX(version), 0) AS max_ver "
                    "FROM thesis_checkpoints WHERE ticker = ?"
                ),
                (normalized_ticker,),
            ).fetchone()
            next_version = int(row["max_ver"]) + 1 if row is not None else 1
            checkpoint = ThesisCheckpoint(**thesis.model_dump(), version=next_version)
            conn.execute(
                """
                INSERT INTO thesis_checkpoints (
                    id, ticker, run_id, created_at, stance, conviction_notes,
                    kpis_json, invalidation_triggers_json, catalysts_json,
                    valuation_snapshot_json, horizon, expected_annual_return,
                    confidence_band, supporting_evidence_json,
                    contradictory_evidence_json, parent_checkpoint_id, version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    checkpoint.id,
                    checkpoint.ticker,
                    checkpoint.run_id,
                    _to_iso_utc(checkpoint.created_at),
                    checkpoint.stance,
                    checkpoint.conviction_notes,
                    json.dumps(checkpoint.kpis, sort_keys=True),
                    json.dumps(checkpoint.invalidation_triggers),
                    json.dumps(checkpoint.catalysts, sort_keys=True),
                    json.dumps(checkpoint.valuation_snapshot, sort_keys=True),
                    checkpoint.horizon,
                    checkpoint.expected_annual_return,
                    checkpoint.confidence_band,
                    json.dumps(checkpoint.supporting_evidence),
                    json.dumps(checkpoint.contradictory_evidence),
                    checkpoint.parent_checkpoint_id,
                    checkpoint.version,
                ),
            )
        return checkpoint

    def list_thesis_checkpoints(self, ticker: str) -> list[ThesisCheckpoint]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM thesis_checkpoints
                WHERE ticker = ?
                ORDER BY created_at DESC, version DESC
                """,
                (ticker.strip().upper(),),
            ).fetchall()
        return [
            ThesisCheckpoint(
                id=row["id"],
                ticker=row["ticker"],
                run_id=row["run_id"],
                created_at=_from_iso_utc(row["created_at"]),
                stance=row["stance"],
                conviction_notes=row["conviction_notes"],
                kpis=json.loads(row["kpis_json"]),
                invalidation_triggers=json.loads(row["invalidation_triggers_json"]),
                catalysts=json.loads(row["catalysts_json"]),
                valuation_snapshot=json.loads(row["valuation_snapshot_json"]),
                horizon=row["horizon"],
                expected_annual_return=row["expected_annual_return"],
                confidence_band=row["confidence_band"],
                supporting_evidence=json.loads(row["supporting_evidence_json"]),
                contradictory_evidence=json.loads(row["contradictory_evidence_json"]),
                parent_checkpoint_id=row["parent_checkpoint_id"],
                version=row["version"],
            )
            for row in rows
        ]

    def upsert_portfolio_holding(self, holding: PortfolioHolding) -> PortfolioHolding:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO portfolio_holdings (
                    ticker, shares, avg_cost, sector, business_model,
                    acquired_at, notes, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticker) DO UPDATE SET
                    shares = excluded.shares,
                    avg_cost = excluded.avg_cost,
                    sector = excluded.sector,
                    business_model = excluded.business_model,
                    acquired_at = excluded.acquired_at,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (
                    holding.ticker,
                    holding.shares,
                    holding.avg_cost,
                    holding.sector,
                    holding.business_model,
                    holding.acquired_at,
                    holding.notes,
                    _to_iso_utc(holding.updated_at),
                ),
            )
        return holding

    def delete_portfolio_holding(self, ticker: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM portfolio_holdings WHERE ticker = ?",
                (ticker.strip().upper(),),
            )
            return cur.rowcount > 0

    def list_portfolio_holdings(self) -> list[PortfolioHolding]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM portfolio_holdings ORDER BY ticker ASC").fetchall()
        return [
            PortfolioHolding(
                ticker=row["ticker"],
                shares=float(row["shares"]),
                avg_cost=float(row["avg_cost"]),
                sector=row["sector"],
                business_model=row["business_model"],
                acquired_at=row["acquired_at"],
                notes=row["notes"],
                updated_at=_from_iso_utc(row["updated_at"]),
            )
            for row in rows
        ]

    def append_paper_trade(self, trade: PaperTradeRecord) -> PaperTradeRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO paper_trades (
                    id, portfolio_name, strategy_id, trade_date, ticker, side,
                    shares, price, gross_notional, commission_usd, slippage_usd,
                    rationale, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trade.id,
                    trade.portfolio_name,
                    trade.strategy_id,
                    trade.trade_date,
                    trade.ticker,
                    trade.side,
                    trade.shares,
                    trade.price,
                    trade.gross_notional,
                    trade.commission_usd,
                    trade.slippage_usd,
                    trade.rationale,
                    _to_iso_utc(trade.created_at),
                ),
            )
        return trade

    def list_paper_trades(self, portfolio_name: str) -> list[PaperTradeRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM paper_trades
                WHERE portfolio_name = ?
                ORDER BY trade_date ASC, created_at ASC
                """,
                (portfolio_name,),
            ).fetchall()
        return [
            PaperTradeRecord(
                id=row["id"],
                portfolio_name=row["portfolio_name"],
                strategy_id=row["strategy_id"],
                trade_date=row["trade_date"],
                ticker=row["ticker"],
                side=row["side"],
                shares=float(row["shares"]),
                price=float(row["price"]),
                gross_notional=float(row["gross_notional"]),
                commission_usd=float(row["commission_usd"]),
                slippage_usd=float(row["slippage_usd"]),
                rationale=row["rationale"],
                created_at=_from_iso_utc(row["created_at"]),
            )
            for row in rows
        ]

    def append_paper_portfolio_snapshot(
        self, snapshot: PaperPortfolioSnapshot
    ) -> PaperPortfolioSnapshot:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO paper_portfolio_snapshots (
                    id, portfolio_name, strategy_id, as_of_date, cash_usd,
                    equity_value_usd, total_value_usd, holdings_json,
                    cumulative_return, max_drawdown, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    snapshot.id,
                    snapshot.portfolio_name,
                    snapshot.strategy_id,
                    snapshot.as_of_date,
                    snapshot.cash_usd,
                    snapshot.equity_value_usd,
                    snapshot.total_value_usd,
                    json.dumps(snapshot.holdings, sort_keys=True),
                    snapshot.cumulative_return,
                    snapshot.max_drawdown,
                    _to_iso_utc(snapshot.created_at),
                ),
            )
        return snapshot

    def list_paper_portfolio_snapshots(self, portfolio_name: str) -> list[PaperPortfolioSnapshot]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM paper_portfolio_snapshots
                WHERE portfolio_name = ?
                ORDER BY as_of_date ASC, created_at ASC
                """,
                (portfolio_name,),
            ).fetchall()
        return [
            PaperPortfolioSnapshot(
                id=row["id"],
                portfolio_name=row["portfolio_name"],
                strategy_id=row["strategy_id"],
                as_of_date=row["as_of_date"],
                cash_usd=float(row["cash_usd"]),
                equity_value_usd=float(row["equity_value_usd"]),
                total_value_usd=float(row["total_value_usd"]),
                holdings=json.loads(row["holdings_json"]),
                cumulative_return=float(row["cumulative_return"]),
                max_drawdown=float(row["max_drawdown"]),
                created_at=_from_iso_utc(row["created_at"]),
            )
            for row in rows
        ]

    def append_validation_experiment(
        self, record: ValidationExperimentRecord
    ) -> ValidationExperimentRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO validation_experiments (
                    experiment_id, strategy_id, strategy_version, as_of_start,
                    as_of_end, universe_json, parameters_json, metrics_json,
                    bias_disclosures_json, status, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.experiment_id,
                    record.strategy_id,
                    record.strategy_version,
                    record.as_of_start,
                    record.as_of_end,
                    json.dumps(record.universe_tickers),
                    json.dumps(record.parameters, sort_keys=True),
                    json.dumps(record.metrics, sort_keys=True),
                    json.dumps(record.bias_disclosures),
                    record.status,
                    record.notes,
                    _to_iso_utc(record.created_at),
                ),
            )
        return record

    def list_validation_experiments(
        self, strategy_id: str | None = None
    ) -> list[ValidationExperimentRecord]:
        with self._connect() as conn:
            if strategy_id:
                rows = conn.execute(
                    """
                    SELECT * FROM validation_experiments
                    WHERE strategy_id = ?
                    ORDER BY created_at DESC
                    """,
                    (strategy_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM validation_experiments ORDER BY created_at DESC"
                ).fetchall()
        return [
            ValidationExperimentRecord(
                experiment_id=row["experiment_id"],
                strategy_id=row["strategy_id"],
                strategy_version=row["strategy_version"],
                as_of_start=row["as_of_start"],
                as_of_end=row["as_of_end"],
                universe_tickers=json.loads(row["universe_json"]),
                parameters=json.loads(row["parameters_json"]),
                metrics=json.loads(row["metrics_json"]),
                bias_disclosures=json.loads(row["bias_disclosures_json"]),
                status=row["status"],
                notes=row["notes"],
                created_at=_from_iso_utc(row["created_at"]),
            )
            for row in rows
        ]

    def append_catalyst_outcome(self, outcome: CatalystOutcomeRecord) -> CatalystOutcomeRecord:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO catalyst_outcomes (
                    id, thesis_checkpoint_id, ticker, catalyst_label,
                    predicted_probability, outcome_occurred, resolved_at,
                    notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    outcome.id,
                    outcome.thesis_checkpoint_id,
                    outcome.ticker,
                    outcome.catalyst_label,
                    outcome.predicted_probability,
                    1 if outcome.outcome_occurred else 0,
                    outcome.resolved_at,
                    outcome.notes,
                    _to_iso_utc(outcome.created_at),
                ),
            )
        return outcome

    def list_catalyst_outcomes(self, ticker: str | None = None) -> list[CatalystOutcomeRecord]:
        with self._connect() as conn:
            if ticker:
                rows = conn.execute(
                    """
                    SELECT * FROM catalyst_outcomes
                    WHERE ticker = ?
                    ORDER BY resolved_at DESC, created_at DESC
                    """,
                    (ticker.strip().upper(),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM catalyst_outcomes ORDER BY resolved_at DESC, created_at DESC"
                ).fetchall()
        return [
            CatalystOutcomeRecord(
                id=row["id"],
                thesis_checkpoint_id=row["thesis_checkpoint_id"],
                ticker=row["ticker"],
                catalyst_label=row["catalyst_label"],
                predicted_probability=float(row["predicted_probability"]),
                outcome_occurred=bool(row["outcome_occurred"]),
                resolved_at=row["resolved_at"],
                notes=row["notes"],
                created_at=_from_iso_utc(row["created_at"]),
            )
            for row in rows
        ]
