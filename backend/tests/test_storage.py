from __future__ import annotations

import ast
import sqlite3
import threading
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from ofnir.config import Settings, get_settings
from ofnir.storage.db import init_db
from ofnir.storage.models import (
    CacheRecord,
    DossierRunRecord,
    FilingChunk,
    FinancialFact,
    MacroObservation,
    PriceBar,
    ThesisCheckpointCreate,
)
from ofnir.storage.repository import StorageRepository


def _make_cache_record(
    ticker: str = "MSFT",
    provider: str = "sec_edgar",
    record_type: str = "10-K",
    retrieved_at: datetime | None = None,
    ttl_seconds: int = 3600,
    content_hash: str = "hash-1",
) -> CacheRecord:
    return CacheRecord(
        ticker=ticker,
        provider=provider,
        record_type=record_type,
        endpoint_or_accession="0000950170-25-000001",
        as_of_date="2025-06-30",
        filed_at="2025-07-30",
        retrieved_at=retrieved_at or datetime(2026, 11, 29, 12, 0, tzinfo=UTC),
        ttl_seconds=ttl_seconds,
        content_hash=content_hash,
        raw_json={"form": "10-K", "ticker": ticker},
        summary_text="Annual report filing",
    )


def test_wal_mode_and_schema_initialized(tmp_path: Path) -> None:
    db_path = tmp_path / "ofnir.db"
    conn = init_db(db_path)
    try:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        busy_timeout = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
        foreign_keys = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert str(journal_mode).lower() == "wal"
        assert int(busy_timeout) == 5000
        assert int(foreign_keys) == 1

        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table', 'trigger')"
        ).fetchall()
        names = {row[0] for row in rows}
        expected_tables = {
            "cache_records",
            "filing_chunks",
            "filing_chunks_fts",
            "financial_facts",
            "price_bars",
            "macro_observations",
            "dossier_runs",
            "thesis_checkpoints",
        }
        assert expected_tables.issubset(names)
    finally:
        conn.close()


def test_append_only_cache_record_and_ttl_lookup(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "ofnir.db")
    t0 = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)
    t1 = t0 + timedelta(minutes=30)

    first = _make_cache_record(retrieved_at=t0, ttl_seconds=3600, content_hash="h1")
    second = _make_cache_record(retrieved_at=t1, ttl_seconds=3600, content_hash="h2")

    first_id = repo.append_cache_record(first)
    second_id = repo.append_cache_record(second)
    assert first_id != second_id

    # Both records remain persisted (append-only)
    fetched_first = repo.get_cache_record(first_id)
    fetched_second = repo.get_cache_record(second_id)
    assert fetched_first is not None and fetched_first.content_hash == "h1"
    assert fetched_second is not None and fetched_second.content_hash == "h2"

    # Fresh lookup returns newest record within TTL
    fresh = repo.get_latest_fresh_cache(
        "MSFT", "sec_edgar", "10-K", now_utc=t1 + timedelta(minutes=10)
    )
    assert fresh is not None
    assert fresh.id == second_id

    # Expired lookup returns None
    expired = repo.get_latest_fresh_cache(
        "MSFT", "sec_edgar", "10-K", now_utc=t1 + timedelta(hours=2)
    )
    assert expired is None


def test_fts5_filing_chunk_search_and_snippet(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "ofnir.db")
    cache_id = repo.append_cache_record(_make_cache_record(ticker="VETO"))

    chunks = [
        FilingChunk(
            cache_record_id=cache_id,
            ticker="VETO",
            form_type="10-K",
            section_title="Item 1A. Risk Factors",
            filed_at="2026-03-01",
            chunk_index=0,
            content=(
                "Management concluded there is substantial doubt about the company's "
                "ability to continue as a going concern within twelve months."
            ),
        ),
        FilingChunk(
            cache_record_id=cache_id,
            ticker="VETO",
            form_type="10-K",
            section_title="Item 7. MD&A",
            filed_at="2026-03-01",
            chunk_index=1,
            content="Revenue declined sharply due to customer churn and margin pressure.",
        ),
    ]
    inserted = repo.insert_filing_chunks(chunks)
    assert inserted == 2

    by_record = repo.get_chunks_by_cache_record(cache_id)
    assert len(by_record) == 2
    assert by_record[0].chunk_index == 0

    matches = repo.search_filing_chunks("VETO", "going concern", limit=5)
    assert len(matches) == 1
    assert matches[0]["cache_record_id"] == cache_id
    assert "<mark>" in matches[0]["snippet"]
    assert "</mark>" in matches[0]["snippet"]
    assert "concern" in matches[0]["snippet"].lower()


def test_concurrent_wal_reads_and_writes(tmp_path: Path) -> None:
    db_path = tmp_path / "concurrent.db"
    repo = StorageRepository(db_path)
    seed_id = repo.append_cache_record(_make_cache_record(ticker="MSFT"))

    errors: list[Exception] = []

    def writer(worker_idx: int) -> None:
        try:
            local_repo = StorageRepository(db_path)
            for step in range(15):
                rec_id = local_repo.append_cache_record(
                    _make_cache_record(
                        ticker="MSFT",
                        record_type=f"quote-{worker_idx}-{step}",
                        content_hash=f"hash-{worker_idx}-{step}",
                    )
                )
                local_repo.insert_filing_chunks(
                    [
                        FilingChunk(
                            cache_record_id=rec_id,
                            ticker="MSFT",
                            form_type="10-Q",
                            section_title="Item 2",
                            filed_at="2026-08-01",
                            chunk_index=step,
                            content=f"Cloud backlog expanded in quarter {worker_idx}-{step}.",
                        )
                    ]
                )
        except Exception as exc:  # pragma: no cover - asserted empty
            errors.append(exc)

    def reader() -> None:
        try:
            local_repo = StorageRepository(db_path)
            for _ in range(25):
                rec = local_repo.get_cache_record(seed_id)
                assert rec is not None
                local_repo.search_filing_chunks("MSFT", "backlog", limit=5)
        except Exception as exc:  # pragma: no cover - asserted empty
            errors.append(exc)

    threads = [
        threading.Thread(target=writer, args=(0,)),
        threading.Thread(target=writer, args=(1,)),
        threading.Thread(target=reader),
        threading.Thread(target=reader),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert errors == []


def test_thesis_checkpoint_immutable_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "ofnir.db"
    repo = StorageRepository(db_path)
    run = DossierRunRecord(
        ticker="MSFT",
        quant_json={"roic": 0.28},
        risk_json={"status": "CLEAR", "flags": []},
        qualitative_json={},
        data_freshness_json={"prices": "2026-11-28"},
        is_placeholder_fixture=True,
    )
    run_id = repo.save_dossier_run(run)
    assert repo.get_latest_dossier_run("MSFT") is not None
    assert len(repo.list_watchlist_runs()) == 1

    cp1 = repo.create_thesis_checkpoint(
        ThesisCheckpointCreate(
            ticker="MSFT",
            run_id=run_id,
            stance="Buy",
            conviction_notes="Durable enterprise cloud compounding.",
            kpis=[{"name": "Azure YoY Growth", "target": ">= 28%", "cadence": "quarterly"}],
            invalidation_triggers=["Operating margin falls below 38%"],
            catalysts=[{"event": "AI Copilot ARPU disclosure", "probability": 0.65}],
            valuation_snapshot={"price": 420.0, "implied_growth": 0.11},
        )
    )
    cp2 = repo.create_thesis_checkpoint(
        ThesisCheckpointCreate(
            ticker="MSFT",
            run_id=run_id,
            stance="Watch",
            conviction_notes="Re-checking valuation after multiple expansion.",
            kpis=[{"name": "FCF Conversion", "target": ">= 85%", "cadence": "quarterly"}],
            invalidation_triggers=["Capex ROI deteriorates"],
            catalysts=[{"event": "FY27 guidance", "probability": 0.55}],
            valuation_snapshot={"price": 455.0, "implied_growth": 0.14},
        )
    )
    assert cp1.id != cp2.id

    # Reload repository against same DB file to prove persistence across restarts
    reloaded = StorageRepository(db_path)
    history = reloaded.list_thesis_checkpoints("MSFT")
    assert len(history) == 2
    assert {item.stance for item in history} == {"Buy", "Watch"}
    assert {item.id for item in history} == {cp1.id, cp2.id}


def test_facts_prices_macro_and_pure_models_isolation(tmp_path: Path) -> None:
    repo = StorageRepository(tmp_path / "ofnir.db")
    cache_id = repo.append_cache_record(_make_cache_record(ticker="MSFT"))

    # Point-in-time facts: two filings for same fiscal period must both be preserved
    facts = [
        FinancialFact(
            ticker="MSFT",
            metric="revenue",
            fiscal_year=2024,
            fiscal_period="FY",
            period_end="2024-06-30",
            filed_at="2024-07-30",
            accession_no="0000950170-24-000001",
            value=245_122_000_000.0,
            unit="USD",
            cache_record_id=cache_id,
        ),
        FinancialFact(
            ticker="MSFT",
            metric="revenue",
            fiscal_year=2024,
            fiscal_period="FY",
            period_end="2024-06-30",
            filed_at="2025-07-30",
            accession_no="0000950170-25-000001",
            value=245_122_000_000.0,
            unit="USD",
            cache_record_id=cache_id,
        ),
    ]
    assert repo.upsert_financial_facts(facts) == 2
    assert len(repo.get_financial_facts("MSFT")) == 2

    bars = [
        PriceBar(
            ticker="MSFT",
            trade_date="2026-11-28",
            open=418.0,
            high=422.5,
            low=417.2,
            close=421.0,
            adj_close=421.0,
            volume=18_400_000,
            cache_record_id=cache_id,
        )
    ]
    assert repo.upsert_price_bars(bars) == 1
    assert len(repo.get_price_bars("MSFT")) == 1

    obs = [
        MacroObservation(
            series_id="DGS10",
            obs_date="2026-11-27",
            realtime_start="2026-11-28",
            value=4.25,
            cache_record_id=cache_id,
        )
    ]
    assert repo.upsert_macro_observations(obs) == 1
    assert len(repo.get_macro_observations("DGS10")) == 1

    settings = get_settings()
    assert isinstance(settings, Settings)

    # Pre-Flight Ruling 1: models.py and storage/__init__.py must have zero sqlite3/db imports
    storage_dir = Path(__file__).resolve().parents[1] / "ofnir" / "storage"
    for filename in ("models.py", "__init__.py"):
        tree = ast.parse((storage_dir / filename).read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
        assert "sqlite3" not in imported
        assert not any(mod.endswith(".db") or mod == "db" for mod in imported)


def test_fts5_ticker_unindexed_and_syntax_error_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = StorageRepository(tmp_path / "ofnir.db")
    cache_id = repo.append_cache_record(_make_cache_record(ticker="VETO"))
    repo.insert_filing_chunks(
        [
            FilingChunk(
                cache_record_id=cache_id,
                ticker="VETO",
                form_type="10-K",
                section_title="Item 1A. Risk Factors",
                filed_at="2026-03-01",
                chunk_index=0,
                content="Annual 10-K filing discussing liquidity covenants and debt maturity.",
            )
        ]
    )

    # Ticker column is UNINDEXED, so searching for the ticker name itself must not false-match
    assert repo.search_filing_chunks("VETO", "veto", limit=5) == []

    # Hyphenated FTS5 syntax errors (e.g. '10-K' parsed as column K) fall back to quoted phrase
    hyphen_matches = repo.search_filing_chunks("VETO", "10-K", limit=5)
    assert len(hyphen_matches) == 1
    assert "<mark>10-K</mark>" in hyphen_matches[0]["snippet"]

    # Non-syntax OperationalError (e.g. database is locked) must propagate without retrying
    calls = 0

    class _LockedConn:
        def execute(self, *_args: object, **_kwargs: object) -> object:
            nonlocal calls
            calls += 1
            raise sqlite3.OperationalError("database is locked")

    @contextmanager
    def _locked_connect():
        yield _LockedConn()

    monkeypatch.setattr(repo, "_connect", _locked_connect)
    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
        repo.search_filing_chunks("VETO", "liquidity", limit=5)
    assert calls == 1
