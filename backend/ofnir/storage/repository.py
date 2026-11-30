"""Append-only SQLite WAL+FTS5 repository for Ofnir data and thesis checkpoints."""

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
    DossierRunRecord,
    FilingChunk,
    FinancialFact,
    MacroObservation,
    PriceBar,
    ThesisCheckpoint,
    ThesisCheckpointCreate,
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

    def append_cache_record(self, record: CacheRecord) -> str:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cache_records (
                    id, ticker, provider, record_type, endpoint_or_accession,
                    as_of_date, filed_at, retrieved_at, ttl_seconds,
                    content_hash, raw_json, summary_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                ),
            )
        return record.id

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
                WHERE ticker = ? AND provider = ? AND record_type = ?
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

    def get_cache_record(self, cache_record_id: str) -> CacheRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM cache_records WHERE id = ?",
                (cache_record_id,),
            ).fetchone()
        return None if row is None else self._row_to_cache_record(row)

    def insert_filing_chunks(self, chunks: list[FilingChunk]) -> int:
        if not chunks:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO filing_chunks (
                    cache_record_id, ticker, form_type, section_title,
                    filed_at, chunk_index, content
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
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
                    )
                    for chunk in chunks
                ],
            )
        return len(chunks)

    def search_filing_chunks(
        self,
        ticker: str,
        query: str,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        cleaned_query = query.strip()
        if not cleaned_query or limit <= 0:
            return []
        normalized_ticker = ticker.strip().upper()
        sql = """
            SELECT
                fc.id,
                fc.cache_record_id,
                fc.ticker,
                fc.form_type,
                fc.section_title,
                fc.filed_at,
                fc.chunk_index,
                fc.content,
                snippet(filing_chunks_fts, 2, '<mark>', '</mark>', '...', 24) AS snippet,
                bm25(filing_chunks_fts) AS rank
            FROM filing_chunks_fts
            JOIN filing_chunks AS fc ON fc.id = filing_chunks_fts.rowid
            WHERE fc.ticker = ? AND filing_chunks_fts MATCH ?
            ORDER BY bm25(filing_chunks_fts)
            LIMIT ?
        """
        with self._connect() as conn:
            try:
                rows = conn.execute(sql, (normalized_ticker, cleaned_query, limit)).fetchall()
            except sqlite3.OperationalError as exc:
                if not _is_fts5_syntax_error(exc):
                    raise
                escaped = '"' + cleaned_query.replace('"', '""') + '"'
                rows = conn.execute(sql, (normalized_ticker, escaped, limit)).fetchall()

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
            )
            for row in rows
        ]

    def upsert_financial_facts(self, facts: list[FinancialFact]) -> int:
        if not facts:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO financial_facts (
                    ticker, metric, fiscal_year, fiscal_period, period_end,
                    filed_at, accession_no, value, unit, cache_record_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (ticker, metric, fiscal_year, fiscal_period, filed_at, accession_no)
                DO UPDATE SET
                    period_end = excluded.period_end,
                    value = excluded.value,
                    unit = excluded.unit,
                    cache_record_id = excluded.cache_record_id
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
                    )
                    for fact in facts
                ],
            )
        return len(facts)

    def get_financial_facts(self, ticker: str) -> list[FinancialFact]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM financial_facts
                WHERE ticker = ?
                ORDER BY fiscal_year ASC, fiscal_period ASC, filed_at ASC
                """,
                (ticker.strip().upper(),),
            ).fetchall()
        return [FinancialFact(**dict(row)) for row in rows]

    def upsert_price_bars(self, bars: list[PriceBar]) -> int:
        if not bars:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO price_bars (
                    ticker, trade_date, open, high, low, close, adj_close, volume, cache_record_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (ticker, trade_date)
                DO UPDATE SET
                    open = excluded.open,
                    high = excluded.high,
                    low = excluded.low,
                    close = excluded.close,
                    adj_close = excluded.adj_close,
                    volume = excluded.volume,
                    cache_record_id = excluded.cache_record_id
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
                    )
                    for bar in bars
                ],
            )
        return len(bars)

    def get_price_bars(self, ticker: str) -> list[PriceBar]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM price_bars
                WHERE ticker = ?
                ORDER BY trade_date ASC
                """,
                (ticker.strip().upper(),),
            ).fetchall()
        return [PriceBar(**dict(row)) for row in rows]

    def upsert_macro_observations(self, obs: list[MacroObservation]) -> int:
        if not obs:
            return 0
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO macro_observations (
                    series_id, obs_date, realtime_start, value, cache_record_id
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (series_id, obs_date, realtime_start)
                DO UPDATE SET
                    value = excluded.value,
                    cache_record_id = excluded.cache_record_id
                """,
                [
                    (
                        item.series_id,
                        item.obs_date,
                        item.realtime_start,
                        item.value,
                        item.cache_record_id,
                    )
                    for item in obs
                ],
            )
        return len(obs)

    def get_macro_observations(self, series_id: str) -> list[MacroObservation]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM macro_observations
                WHERE series_id = ?
                ORDER BY obs_date ASC, realtime_start ASC
                """,
                (series_id.strip().upper(),),
            ).fetchall()
        return [MacroObservation(**dict(row)) for row in rows]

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
        checkpoint = ThesisCheckpoint(**thesis.model_dump())
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO thesis_checkpoints (
                    id, ticker, run_id, created_at, stance, conviction_notes,
                    kpis_json, invalidation_triggers_json, catalysts_json, valuation_snapshot_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                ),
            )
        return checkpoint

    def list_thesis_checkpoints(self, ticker: str) -> list[ThesisCheckpoint]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM thesis_checkpoints
                WHERE ticker = ?
                ORDER BY created_at DESC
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
            )
            for row in rows
        ]
