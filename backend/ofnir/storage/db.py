"""SQLite WAL + FTS5 + JSON1 connection, schema initialization, and idempotent migrations."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_VERSION = 3

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cache_records (
    id TEXT PRIMARY KEY,
    ticker TEXT NOT NULL,
    provider TEXT NOT NULL,
    record_type TEXT NOT NULL,
    endpoint_or_accession TEXT NOT NULL DEFAULT '',
    as_of_date TEXT NOT NULL,
    filed_at TEXT,
    retrieved_at TEXT NOT NULL,
    ttl_seconds INTEGER NOT NULL CHECK (ttl_seconds >= 0),
    content_hash TEXT NOT NULL,
    raw_json TEXT NOT NULL,
    summary_text TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'complete' CHECK (status IN ('complete', 'partial', 'failed')),
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS filings (
    accession_no TEXT PRIMARY KEY,
    ticker TEXT NOT NULL,
    cik TEXT NOT NULL DEFAULT '',
    form_type TEXT NOT NULL,
    filed_at TEXT NOT NULL,
    accepted_at TEXT,
    report_date TEXT,
    primary_document TEXT NOT NULL DEFAULT '',
    is_amendment INTEGER NOT NULL DEFAULT 0,
    items_json TEXT NOT NULL DEFAULT '[]',
    description TEXT NOT NULL DEFAULT '',
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id)
);

CREATE INDEX IF NOT EXISTS idx_filings_ticker_filed
    ON filings (ticker, filed_at DESC, form_type);

CREATE TABLE IF NOT EXISTS filing_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    ticker TEXT NOT NULL,
    form_type TEXT NOT NULL,
    section_title TEXT NOT NULL,
    filed_at TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    accession_no TEXT NOT NULL DEFAULT ''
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
    period_start TEXT,
    duration_days INTEGER,
    form_type TEXT NOT NULL DEFAULT '',
    xbrl_tag TEXT NOT NULL DEFAULT '',
    is_derived INTEGER NOT NULL DEFAULT 0,
    currency TEXT NOT NULL DEFAULT 'USD',
    PRIMARY KEY (ticker, metric, fiscal_year, fiscal_period, filed_at, accession_no)
);

CREATE INDEX IF NOT EXISTS idx_financial_facts_ticker
    ON financial_facts (ticker, fiscal_year, fiscal_period, filed_at);

CREATE INDEX IF NOT EXISTS idx_financial_facts_pit
    ON financial_facts (ticker, filed_at, metric);

CREATE TABLE IF NOT EXISTS price_bars (
    ticker TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    open REAL NOT NULL CHECK (open > 0),
    high REAL NOT NULL CHECK (high > 0 AND high >= low),
    low REAL NOT NULL CHECK (low > 0),
    close REAL NOT NULL CHECK (close > 0),
    adj_close REAL NOT NULL CHECK (adj_close > 0),
    volume INTEGER NOT NULL CHECK (volume >= 0),
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    split_factor REAL NOT NULL DEFAULT 1.0 CHECK (split_factor > 0),
    div_cash REAL NOT NULL DEFAULT 0.0 CHECK (div_cash >= 0),
    adj_open REAL,
    adj_high REAL,
    adj_low REAL,
    adj_volume INTEGER,
    PRIMARY KEY (ticker, trade_date)
);

CREATE TABLE IF NOT EXISTS corporate_actions (
    ticker TEXT NOT NULL,
    ex_date TEXT NOT NULL,
    action_type TEXT NOT NULL,
    ratio_or_amount REAL NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}',
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    PRIMARY KEY (ticker, ex_date, action_type)
);

CREATE INDEX IF NOT EXISTS idx_corporate_actions_ticker
    ON corporate_actions (ticker, ex_date DESC);

CREATE TABLE IF NOT EXISTS insider_transactions (
    ticker TEXT NOT NULL,
    accession_no TEXT NOT NULL,
    filed_at TEXT NOT NULL,
    transaction_date TEXT NOT NULL,
    insider_name TEXT NOT NULL,
    insider_title TEXT NOT NULL DEFAULT '',
    is_officer INTEGER NOT NULL DEFAULT 0,
    is_director INTEGER NOT NULL DEFAULT 0,
    is_ten_percent_owner INTEGER NOT NULL DEFAULT 0,
    transaction_code TEXT NOT NULL,
    shares REAL NOT NULL,
    price_per_share REAL,
    shares_owned_after REAL,
    is_direct INTEGER NOT NULL DEFAULT 1,
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    PRIMARY KEY (ticker, accession_no, insider_name, transaction_date, transaction_code, shares)
);

CREATE INDEX IF NOT EXISTS idx_insider_txns_ticker
    ON insider_transactions (ticker, filed_at DESC);

CREATE TABLE IF NOT EXISTS macro_observations (
    series_id TEXT NOT NULL,
    obs_date TEXT NOT NULL,
    realtime_start TEXT NOT NULL,
    value REAL NOT NULL,
    cache_record_id TEXT NOT NULL REFERENCES cache_records(id),
    realtime_end TEXT NOT NULL DEFAULT '9999-12-31',
    PRIMARY KEY (series_id, obs_date, realtime_start)
);

CREATE INDEX IF NOT EXISTS idx_macro_observations_pit
    ON macro_observations (series_id, obs_date, realtime_start DESC);

CREATE TABLE IF NOT EXISTS security_master (
    ticker TEXT PRIMARY KEY,
    cik TEXT NOT NULL DEFAULT '',
    company_name TEXT NOT NULL DEFAULT '',
    sector TEXT NOT NULL DEFAULT 'Unknown',
    industry TEXT NOT NULL DEFAULT 'Unknown',
    business_model TEXT NOT NULL DEFAULT 'operating',
    exchange TEXT NOT NULL DEFAULT 'US',
    status TEXT NOT NULL DEFAULT 'active',
    delisted_date TEXT,
    fiscal_year_end_mmdd TEXT,
    updated_at TEXT NOT NULL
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
    valuation_snapshot_json TEXT NOT NULL,
    horizon TEXT NOT NULL DEFAULT 'long_term',
    expected_annual_return REAL,
    confidence_band TEXT NOT NULL DEFAULT 'medium',
    supporting_evidence_json TEXT NOT NULL DEFAULT '[]',
    contradictory_evidence_json TEXT NOT NULL DEFAULT '[]',
    parent_checkpoint_id TEXT,
    version INTEGER NOT NULL DEFAULT 1
);

CREATE INDEX IF NOT EXISTS idx_thesis_checkpoints_ticker
    ON thesis_checkpoints (ticker, created_at DESC);
CREATE TABLE IF NOT EXISTS portfolio_holdings (
    ticker TEXT PRIMARY KEY,
    shares REAL NOT NULL CHECK(shares >= 0),
    avg_cost REAL NOT NULL CHECK(avg_cost > 0),
    sector TEXT NOT NULL DEFAULT 'Unclassified',
    business_model TEXT NOT NULL DEFAULT 'operating',
    acquired_at TEXT,
    notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS paper_trades (
    id TEXT PRIMARY KEY,
    portfolio_name TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    trade_date TEXT NOT NULL,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL CHECK(side IN ('BUY', 'SELL')),
    shares REAL NOT NULL CHECK(shares > 0),
    price REAL NOT NULL CHECK(price > 0),
    gross_notional REAL NOT NULL CHECK(gross_notional >= 0),
    commission_usd REAL NOT NULL DEFAULT 0.0,
    slippage_usd REAL NOT NULL DEFAULT 0.0,
    rationale TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_paper_trades_portfolio
    ON paper_trades (portfolio_name, trade_date ASC);

CREATE TABLE IF NOT EXISTS paper_portfolio_snapshots (
    id TEXT PRIMARY KEY,
    portfolio_name TEXT NOT NULL,
    strategy_id TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    cash_usd REAL NOT NULL,
    equity_value_usd REAL NOT NULL,
    total_value_usd REAL NOT NULL,
    holdings_json TEXT NOT NULL,
    cumulative_return REAL NOT NULL DEFAULT 0.0,
    max_drawdown REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_paper_snapshots_portfolio
    ON paper_portfolio_snapshots (portfolio_name, as_of_date ASC);

CREATE TABLE IF NOT EXISTS validation_experiments (
    experiment_id TEXT PRIMARY KEY,
    strategy_id TEXT NOT NULL,
    strategy_version TEXT NOT NULL,
    as_of_start TEXT NOT NULL,
    as_of_end TEXT NOT NULL,
    universe_json TEXT NOT NULL,
    parameters_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    bias_disclosures_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_validation_experiments_strategy
    ON validation_experiments (strategy_id, created_at DESC);

CREATE TABLE IF NOT EXISTS catalyst_outcomes (
    id TEXT PRIMARY KEY,
    thesis_checkpoint_id TEXT NOT NULL,
    ticker TEXT NOT NULL,
    catalyst_label TEXT NOT NULL,
    predicted_probability REAL NOT NULL CHECK(
        predicted_probability >= 0.0 AND predicted_probability <= 1.0
    ),
    outcome_occurred INTEGER NOT NULL CHECK(outcome_occurred IN (0, 1)),
    resolved_at TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_catalyst_outcomes_ticker
    ON catalyst_outcomes (ticker, resolved_at DESC);
"""

_COLUMN_MIGRATIONS: list[tuple[str, str, str]] = [
    ("cache_records", "status", "TEXT NOT NULL DEFAULT 'complete'"),
    ("cache_records", "error_message", "TEXT"),
    ("filing_chunks", "accession_no", "TEXT NOT NULL DEFAULT ''"),
    ("financial_facts", "period_start", "TEXT"),
    ("financial_facts", "duration_days", "INTEGER"),
    ("financial_facts", "form_type", "TEXT NOT NULL DEFAULT ''"),
    ("financial_facts", "xbrl_tag", "TEXT NOT NULL DEFAULT ''"),
    ("financial_facts", "is_derived", "INTEGER NOT NULL DEFAULT 0"),
    ("financial_facts", "currency", "TEXT NOT NULL DEFAULT 'USD'"),
    ("price_bars", "split_factor", "REAL NOT NULL DEFAULT 1.0"),
    ("price_bars", "div_cash", "REAL NOT NULL DEFAULT 0.0"),
    ("price_bars", "adj_open", "REAL"),
    ("price_bars", "adj_high", "REAL"),
    ("price_bars", "adj_low", "REAL"),
    ("price_bars", "adj_volume", "INTEGER"),
    ("macro_observations", "realtime_end", "TEXT NOT NULL DEFAULT '9999-12-31'"),
    ("thesis_checkpoints", "horizon", "TEXT NOT NULL DEFAULT 'long_term'"),
    ("thesis_checkpoints", "expected_annual_return", "REAL"),
    ("thesis_checkpoints", "confidence_band", "TEXT NOT NULL DEFAULT 'medium'"),
    ("thesis_checkpoints", "supporting_evidence_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("thesis_checkpoints", "contradictory_evidence_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("thesis_checkpoints", "parent_checkpoint_id", "TEXT"),
    ("thesis_checkpoints", "version", "INTEGER NOT NULL DEFAULT 1"),
]


def _existing_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name});").fetchall()
    return {str(row[1]) for row in rows}


def _apply_column_migrations(conn: sqlite3.Connection) -> None:
    table_columns_cache: dict[str, set[str]] = {}
    for table_name, column_name, column_def in _COLUMN_MIGRATIONS:
        if table_name not in table_columns_cache:
            table_columns_cache[table_name] = _existing_columns(conn, table_name)
        if column_name not in table_columns_cache[table_name]:
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def};")
            table_columns_cache[table_name].add(column_name)

    conn.execute("DROP INDEX IF EXISTS idx_cache_records_lookup;")
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_cache_records_lookup
            ON cache_records (ticker, provider, record_type, status, retrieved_at DESC);
        """
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO schema_migrations (version, description)
        VALUES (?, ?)
        """,
        (
            SCHEMA_VERSION,
            "Phase C schema: portfolio, paper portfolios, ledger, catalyst outcomes",
        ),
    )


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
    """Enable persistent WAL mode, initialize schema/FTS5/triggers, and apply migrations."""
    conn = get_connection(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.executescript(SCHEMA_SQL)
    _apply_column_migrations(conn)
    conn.commit()
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn
