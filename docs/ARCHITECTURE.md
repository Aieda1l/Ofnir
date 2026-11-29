# Ofnir — System Architecture

**Status:** Architecture Locked (Milestone 0, 2026-11-29 — pre-code; will be updated to reflect implemented modules as each milestone passes verification)

## 1. High-Level Topology

Ofnir is a single-user, local-first equity research workstation running as two lightweight local processes in development (or FastAPI serving the built Vite SPA bundle):

```text
[Browser UI: Vite + React 19 + TS + Tailwind v4 + Recharts v3]
        |  REST JSON + Server-Sent Events (SSE)
        v
[FastAPI Backend (Python 3.13, uv, single process)]
  ├── providers/     Strict Protocol adapters (SEC EDGAR, Tiingo, Finnhub, FRED) + token-bucket limiter
  ├── storage/       SQLite (WAL + FTS5 + JSON1) append-only cache, facts, bars, macro & theses
  ├── quant/         100% deterministic financial ratios, Reverse-DCF solver & 12m/3y/5y scenarios
  ├── risk/          Non-overridable deterministic Hard Risk Gate (CLEAR / CAUTION / VETO)
  ├── llm/           [Milestone 2] Thin LLMClient protocol over official SDKs (Anthropic + OpenAI/Gemini)
  ├── agents/        [Milestone 2] 3 Qualitative Specialists + Adversarial Bull/Bear + Numeric Verifier
  └── api/           FastAPI routers, Pydantic v2 schemas, native EventSourceResponse SSE
```

## 2. Hard Architectural Boundaries

1. **Zero Vendor SDK Leakage:** Only modules inside `backend/ofnir/providers/` may import `edgar` (`edgartools`) or perform external financial HTTP requests. Only modules inside `backend/ofnir/llm/` (Milestone 2) may import `anthropic`, `openai`, or `google.genai`. Automated tests enforce this boundary.
2. **Deterministic Math Only:** `backend/ofnir/quant/` and `backend/ofnir/risk/` are pure Python modules with zero network, zero database, and zero LLM dependencies. Every ratio, Reverse-DCF implied growth rate, sensitivity grid cell, probability-weighted scenario return, and Hard Risk Gate status is deterministically computed and unit-tested.
3. **Append-Only Provenance:** Every fetched payload is persisted in SQLite with immutable `cache_record_id` (UUID/hash), `source`, `endpoint_or_accession`, `as_of_date`, `filed_at` (when applicable), `retrieved_at` (UTC ISO-8601), `ttl_seconds`, and `payload_json`. Re-runs within TTL return cached data with zero external requests.
4. **Non-Overridable Hard Risk Gate:** `backend/ofnir/risk/gate.py` evaluates deterministic solvency, coverage, dilution, cash-flow quality, and cached-filing going-concern signals independently of valuation upside. Any tripped veto rule forces `status = "VETO"` at the top level of the dossier response and cannot be averaged away.
5. **Offline Fixture Mode (`OFNIR_OFFLINE_FIXTURE_MODE=true`):** Deterministic local fixtures seed realistic SEC filings, XBRL facts, Tiingo prices, Finnhub news, and FRED macro records (including both a healthy benchmark ticker and a deliberate `VETO` stress-test ticker) so the entire app and Playwright suite run reproducibly with zero external API keys.

## 3. Data Layer Schema Contract (SQLite WAL + FTS5)

SQLite runs with `PRAGMA journal_mode=WAL;`, `PRAGMA busy_timeout=5000;`, `PRAGMA synchronous=NORMAL;`, `PRAGMA foreign_keys=ON;`:

- `cache_records` — append-only provenance ledger (`id`, `ticker`, `provider`, `record_type`, `as_of_date`, `filed_at`, `retrieved_at`, `ttl_seconds`, `content_hash`, `raw_json`, `summary_text`).
- `filing_chunks` + `filing_chunks_fts` (`FTS5`, synced via SQLite triggers) — indexed filing sections (10-K Item 1A/7/8, 10-Q MD&A/footnotes) referencing `cache_record_id` for sub-millisecond `bm25` + `snippet()` retrieval and deterministic going-concern scanning.
- `financial_facts` — normalized point-in-time annual/quarterly line items (`ticker`, `metric`, `fiscal_year`, `fiscal_period`, `period_end`, `filed_at`, `accession_no`, `value`, `unit`, `cache_record_id`).
- `price_bars` — daily adjusted/unadjusted OHLCV (`ticker`, `trade_date`, `open`, `high`, `low`, `close`, `adj_close`, `volume`, `cache_record_id`).
- `macro_observations` — FRED/ALFRED series observations (`series_id`, `obs_date`, `realtime_start`, `value`, `cache_record_id`).
- `dossier_runs` — persisted analysis snapshots (`run_id`, `ticker`, `created_at`, `quant_json`, `risk_json`, `qualitative_json`, `data_freshness_json`, `is_placeholder_fixture`).
- `thesis_checkpoints` — immutable user investment journal (`id`, `ticker`, `run_id`, `created_at`, `stance`, `conviction_notes`, `kpis_json`, `invalidation_triggers_json`, `catalysts_json`, `valuation_snapshot_json`).

## 4. Provider Adapter Contracts ($0 MVP Stack)

| Protocol | Implementation | Rate Limit Guard | Notes |
| :--- | :--- | :--- | :--- |
| `FilingsProvider` | `SecEdgarProvider` (`edgartools`) | `<= 8 req/sec` token bucket | Mandatory `OFNIR_SEC_USER_AGENT`; caches 10-K/10-Q text chunks |
| `FundamentalsProvider` | `SecEdgarXbrlProvider` (`data.sec.gov` / `edgartools`) | Shared SEC bucket | Preserves `accn` + `filed_at`; zero silent restatement overwrite |
| `PriceProvider` | `TiingoPriceProvider` (`httpx`) | `<= 45 req/hr`, `<= 900/day` | Incremental `startDate` delta fetches; 30+ yr adjusted OHLCV |
| `NewsProvider` | `FinnhubNewsProvider` (`httpx`) | `<= 50 req/min` | `/company-news` & `/quote` only; `/stock/candle` explicitly forbidden |
| `MacroProvider` | `FredMacroProvider` (`httpx`) | `<= 100 req/min` | Default baseline series (`DGS10` 10Y Treasury, `FEDFUNDS`, `CPIAUCSL`) with ALFRED vintage support |

## 5. API Surface (Milestone 1)

- `GET /api/health` — liveness, DB WAL status, configured provider flags, offline fixture mode status.
- `GET /api/watchlist` — tracked tickers with latest price, `as_of_date`, and Hard Risk Gate status pill.
- `POST /api/tickers/{symbol}/analyze` — runs pipeline stages and streams progress via FastAPI native `EventSourceResponse` (SSE events: `stage_start`, `stage_complete`, `dossier_ready`, `error`).
- `GET /api/tickers/{symbol}/dossier` — latest persisted dossier snapshot (identity, quant metrics, Reverse-DCF defaults, scenarios, risk gate, provenance badges, news/macro context, qualitative placeholder in M1 / populated in M2).
- `POST /api/tickers/{symbol}/recalculate` — stateless, instant (<20ms) deterministic Reverse-DCF & `12m/3y/5y` scenario recalculation for interactive UI sliders without re-fetching external APIs or calling LLMs.
- `GET /api/evidence/{cache_record_id}` — full provenance metadata + cached excerpt / filing chunk snippet (supports optional `q` FTS5 highlight query).
- `GET /api/tickers/{symbol}/theses` & `POST /api/tickers/{symbol}/theses` — read and append immutable Thesis Checkpoints.

## 6. Known Near-Term Constraints

- **Single-user localhost only:** No multi-user auth, CORS locked to localhost Vite dev/preview origins.
- **Survivorship bias boundary:** Free EOD feeds omit delisted equities; no historical strategy backtesting is exposed.
- **LLM Qualitative Layer sequenced to Milestone 2:** Milestone 1 ships the complete deterministic, citation-backed, risk-gated vertical slice and UI workspace; Milestone 2 activates the `Bull vs. Bear & Forensics` tab with live `LLMClient` specialists, adversarial debate, and numeric citation verification.
