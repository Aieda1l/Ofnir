"""SQLite WAL + FTS5 + JSON1 connection and schema initialization."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS cache_records (
    id TEXT PRIMARY KEY,
    ticker TEXT NOT NULL,
    provider TEXT NOT NULL,
    record_type TEXT NOT NULL,
    endpoint_or_accession TEXT NOT NULL DEFAULT '',
    as_of_date TEXT NOT NULL,
    filed_at TEXT,
    retrieved_at TEXT NOT NULL,
    ttl_seconds INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    summary_text TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_cache_records_lookup
    ON cache_records (ticker, provider, record_type, retrieved_at DESC);

CREATE TABLE IF NOT EXISTS filing_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    ticker TEXT NOT NULL,
    form_type TEXT NOT NULL,
    section_title TEXT NOT NULL,
    filed_at TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_filing_chunks_cache
    ON filing_chunks (cache_record_id, chunk_index);

CREATE INDEX IF NOT EXISTS idx_filing_chunks_ticker
    ON filing_chunks (ticker, filed_at DESC);

CREATE VIRTUAL TABLE IF NOT EXISTS filing_chunks_fts USING fts5(
    ticker UNINDEXED,
    section_title,
    content,
    content='filing_chunks',
    content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS filing_chunks_ai AFTER INSERT ON filing_chunks BEGIN
    INSERT INTO filing_chunks_fts(rowid, ticker, section_title, content)
    VALUES (new.id, new.ticker, new.section_title, new.content);
END;

CREATE TRIGGER IF NOT EXISTS filing_chunks_ad AFTER DELETE ON filing_chunks BEGIN
    INSERT INTO filing_chunks_fts(filing_chunks_fts, rowid, ticker, section_title, content)
    VALUES ('delete', old.id, old.ticker, old.section_title, old.content);
END;

CREATE TRIGGER IF NOT EXISTS filing_chunks_au AFTER UPDATE ON filing_chunks BEGIN
    INSERT INTO filing_chunks_fts(filing_chunks_fts, rowid, ticker, section_title, content)
    VALUES ('delete', old.id, old.ticker, old.section_title, old.content);
    INSERT INTO filing_chunks_fts(rowid, ticker, section_title, content)
    VALUES (new.id, new.ticker, new.section_title, new.content);
END;

CREATE TABLE IF NOT EXISTS financial_facts (
    ticker TEXT NOT NULL,
    metric TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_period TEXT NOT NULL,
    period_end TEXT NOT NULL,
    filed_at TEXT NOT NULL,
    accession_no TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL DEFAULT 'USD',
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    PRIMARY KEY (ticker, metric, fiscal_year, fiscal_period, filed_at, accession_no)
);

CREATE INDEX IF NOT EXISTS idx_financial_facts_ticker
    ON financial_facts (ticker, fiscal_year, fiscal_period, filed_at);

CREATE TABLE IF NOT EXISTS price_bars (
    ticker TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    open REAL NOT NULL,
    high REAL NOT NULL,
    low REAL NOT NULL,
    close REAL NOT NULL,
    adj_close REAL NOT NULL,
    volume INTEGER NOT NULL,
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    PRIMARY KEY (ticker, trade_date)
);

CREATE TABLE IF NOT EXISTS macro_observations (
    series_id TEXT NOT NULL,
    obs_date TEXT NOT NULL,
    realtime_start TEXT NOT NULL,
    value REAL NOT NULL,
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    PRIMARY KEY (series_id, obs_date, realtime_start)
);

CREATE TABLE IF NOT EXISTS dossier_runs (
    run_id TEXT PRIMARY KEY,
    ticker TEXT NOT NULL,
    created_at TEXT NOT NULL,
    quant_json TEXT NOT NULL,
    risk_json TEXT NOT NULL,
    qualitative_json TEXT NOT NULL,
    data_freshness_json TEXT NOT NULL,
    is_placeholder_fixture INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_dossier_runs_ticker
    ON dossier_runs (ticker, created_at DESC);

CREATE TABLE IF NOT EXISTS thesis_checkpoints (
    id TEXT PRIMARY KEY,
    ticker TEXT NOT NULL,
    run_id TEXT REFERENCES dossier_runs(run_id),
    created_at TEXT NOT NULL,
    stance TEXT NOT NULL,
    conviction_notes TEXT NOT NULL DEFAULT '',
    kpis_json TEXT NOT NULL,
    invalidation_triggers_json TEXT NOT NULL,
    catalysts_json TEXT NOT NULL,
    valuation_snapshot_json TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_thesis_checkpoints_ticker
    ON thesis_checkpoints (ticker, created_at DESC);
"""


def get_connection(db_path: Path) -> sqlite3.Connection:
    """Open a Windows-safe SQLite connection with per-connection concurrency PRAGMAs."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(db_path: Path) -> sqlite3.Connection:
    """Enable persistent WAL mode, initialize schema/FTS5/triggers, and return connection."""
    conn = get_connection(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(SCHEMA_SQL)
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.commit()
    return conn
