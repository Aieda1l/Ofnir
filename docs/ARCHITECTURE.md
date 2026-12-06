# Ofnir - System Architecture

**Status:** Implemented & Verified (Phases A-E Complete, 2026-12-06)

## 1. High-Level Topology

Ofnir is a single-user, local-first equity research and investment intelligence platform. In production or single-port local operation, FastAPI serves both `/api/*` endpoints and the built Vite SPA (`frontend/dist`) on one port; in frontend development, Vite proxies `/api/*` to FastAPI:

```text
[Browser UI: Vite 6 + React 19 + TypeScript + Tailwind CSS v4 + Radix UI + Recharts v3]
        |  REST JSON + Native Server-Sent Events (SSE)
        v
[FastAPI Backend (Python 3.13, uv, single process)]
  |-- providers/     Protocol adapters (SEC EDGAR, Tiingo, Finnhub, FRED/ALFRED, HTTP LLM adapters)
  |                  + token-bucket rate limiter, bounded retry/backoff & 8-ticker offline fixtures
  |-- storage/       SQLite (WAL + FTS5 + JSON1) versioned migrations, atomic writes & PIT queries
  |-- quant/         Pure-Python fundamentals, forensic scores, sector-aware valuation & Reverse-DCF
  |-- risk/          Non-overridable context-aware Hard Risk Gate (CLEAR/CAUTION/VETO/INSUFFICIENT_DATA)
  |-- discovery/     Broad-universe eligibility/liquidity filters, peer-relative QVM & trap detectors
  |-- portfolio/     Holdings concentration, covariance shrinkage, stress/ES & sizing recommendations
  |-- thesis/        Versioned falsifiable thesis ledger & material-event health monitoring
  |-- validation/    Point-in-time walk-forward lab, 6-strategy benchmarks, paper book & Brier calibration
  |-- llm/           Thin provider-agnostic LLMClient protocol, LLMRouter & offline deterministic client
  |-- agents/        Prompt-injection sanitizer, 3 specialists, blind Bull/Bear & deterministic verifier
  \-- api/           FastAPI app, Pydantic v2 schemas, native EventSourceResponse SSE & SPA static mount
```

## 2. Hard Architectural Boundaries

1. **Zero Vendor SDK / HTTP Leakage:** Only `backend/ofnir/providers/` imports `edgar` (`edgartools`) or performs outbound HTTP requests (including LLM HTTP calls in `providers/llm_adapters.py`). `quant/`, `risk/`, `discovery/`, `portfolio/`, `thesis/`, `validation/`, `agents/`, and `api/` remain strictly isolated from external I/O SDKs, enforced by automated AST/import tests.
2. **Deterministic Math Only:** All financial metrics, XBRL quarterly reconstructions, Reverse-DCF bisection solutions, sensitivity grids, scenario returns, Monte Carlo distributions, discovery scores, risk gates, portfolio covariance/stress analytics, and Brier calibration scores are computed deterministically in Python—never by an LLM.
3. **Point-in-Time & Append-Only Provenance:** Every fetched payload is persisted atomically in SQLite with immutable `cache_record_id`, `source`, `as_of_date`, `filed_at`, `retrieved_at`, `ttl_seconds`, `status`, and `content_hash`. Point-in-time queries filter strictly on `filed_at` / ALFRED `realtime_start <= as_of_date` to prevent restatement or look-ahead leakage.
4. **Non-Overridable Hard Risk Gate:** `backend/ofnir/risk/gate.py` adapts thresholds by business model (`operating`, `bank`, `reit`, `high_growth`, etc.) and scans cached FTS5 filing chunks for going-concern red flags. Missing core inputs yield `INSUFFICIENT_DATA` rather than `CLEAR`; any tripped veto rule forces top-level `VETO` regardless of valuation upside.
5. **Prompt-Injection Defense & Deterministic Verification:** `backend/ofnir/agents/sanitize.py` neutralizes untrusted instructions inside external filings/news before LLM consumption. Structured claims (`reported_fact`, `calculated_fact`, `interpretation`, `forecast`, `assumption`, `contradiction`) require `cache_record_id` provenance and are checked by `agents/verifier.py` against deterministic quant outputs.
6. **Deterministic Offline Verification (`OFNIR_OFFLINE_FIXTURE_MODE=true`):** Seeds 8 realistic multi-sector fixtures (`MSFT`, `VETO`, `ACME`, `NOVA`, `JPMX`, `OXYZ`, `UTIL`, `CYCL`) so all backend suites, Storybook stories, and Playwright E2E/accessibility checks execute reproducibly with zero external API keys.

## 3. Data Layer Schema (SQLite WAL + FTS5)

SQLite runs with `PRAGMA journal_mode=WAL;`, `PRAGMA busy_timeout=5000;`, `PRAGMA synchronous=NORMAL;`, `PRAGMA foreign_keys=ON;` across 18 tables (`backend/ofnir/storage/db.py`):

- **Provenance & Filings:** `schema_migrations`, `cache_records`, `filings`, `filing_chunks`, `filing_chunks_fts` (FTS5 virtual table synced via triggers).
- **Point-in-Time Market & Financial Data:** `financial_facts` (with `period_start`, `duration_days`, `form_type`, `xbrl_tag`, `is_derived`), `price_bars` (with CHECK constraints), `corporate_actions`, `insider_transactions`, `macro_observations`, `security_master`.
- **Research, Portfolio & Validation Ledgers:** `dossier_runs`, `thesis_checkpoints` (append-only versioned theses), `portfolio_holdings`, `paper_trades`, `paper_portfolio_snapshots`, `validation_experiments`, `catalyst_outcomes`.

## 4. Provider Adapter Stack ($0 Financial Data Cost)

| Protocol / Module | Implementation | Rate Limit / Reliability Controls | Notes |
| :--- | :--- | :--- | :--- |
| `FilingsProvider` | `SecEdgarProvider` (`edgartools` + `submissions/CIK.json`) | `<= 8 req/sec` token bucket, retry/backoff | Multi-form (`10-K`, `10-Q`, `8-K`, amendments, `Form 4`, `DEF 14A`, `SC 13D/13G`, `20-F`/`6-K`) + YTD/Q4 XBRL reconstruction; requires `OFNIR_SEC_USER_AGENT` |
| `PricesProvider` | `TiingoPricesProvider` | `<= 45 req/hr` token bucket, retry/backoff | Incremental sync with overlap-verified split/dividend full re-sync on corporate-action drift |
| `NewsProvider` | `FinnhubNewsProvider` | `<= 50 req/min` token bucket, retry/backoff | `/company-news` and `/quote` only (never `/stock/candle`) |
| `MacroProvider` | `FredMacroProvider` | `<= 100 req/min` token bucket, retry/backoff | Multi-year FRED/ALFRED series with vintage `realtime_start` support |
| `LLMClient` | `LLMRouter` + `providers/llm_adapters.py` | Provider-isolated HTTP + offline fallback | Supports Anthropic, OpenAI, Gemini (header auth `x-goog-api-key`, configurable `GEMINI_MODEL`), self-hosted `chatgpt2api` (`CHATGPT2API_BASE_URL`), local OpenAI-compatible (`OFNIR_LOCAL_LLM_BASE_URL`), or deterministic offline client; explicit primary and Bear routing via `OFNIR_PRIMARY_LLM` and `OFNIR_SECONDARY_LLM` (`auto | same | <provider>`) with schema-guided live payload hydration in `agents/pipeline.py` |

## 5. FastAPI REST & SSE Surface (`backend/ofnir/api/app.py`)

- `GET /api/health` - service status, fixture mode, DB health, provider configuration summary, and active `primary_llm` / `secondary_llm` routes.
- `GET /api/watchlist` - tracked securities with latest price, risk status, and last run timestamp.
- `POST /api/tickers/{symbol}/analyze` - native FastAPI `EventSourceResponse` SSE stream emitting pipeline stage progress (`data_cache`, `deterministic_quant`, `hard_risk_gate`, `qualitative_agents`, `dossier_ready`) and final dossier payload.
- `GET /api/tickers/{symbol}/dossier` - latest persisted dossier (fundamentals, valuation, risk gate, qualitative claims, verification summary, freshness).
- `POST /api/tickers/{symbol}/recalculate` - instant deterministic Reverse-DCF & scenario recalculation for custom WACC, terminal growth, and fade assumptions.
- `GET /api/evidence/{cache_record_id}` - raw source provenance metadata, filing chunks, and excerpts for the UI Evidence Drawer.
- `GET /api/tickers/{symbol}/theses` & `POST /api/tickers/{symbol}/theses` - versioned immutable thesis checkpoints and automated thesis-health assessment.
- `GET /api/discovery/screen` & `POST /api/discovery/screen` - broad-universe screening with medium-term/long-term rankings and compounder/value-trap/deterioration flags.
- `GET /api/portfolio`, `POST /api/portfolio/evaluate`, `POST /api/portfolio/holdings`, `DELETE /api/portfolio/holdings/{symbol}` - portfolio holdings management, concentration/correlation risk, and trade action guidance.
- `POST /api/validation/run`, `GET /api/validation/overview`, `POST /api/validation/outcomes` - 6-strategy walk-forward validation lab, experiment history, and Brier forecast calibration.

## 6. Frontend Workstation Architecture (`frontend/`)

Nordic Editorial Quant Desk aesthetic (`#F8F9FA` light / `#0B0F14` dark, `.tabular-nums` alignment, `lucide-react` iconography) organized into four primary views (`DiscoveryView`, `DossierView` with `SynthesisTab` / `ValuationTab` / `AdversarialTab` / `ThesisTab`, `PortfolioView`, `ValidationView`), global `CommandPalette` (`Cmd/Ctrl+K`), slide-over `EvidenceDrawer`, non-overridable `RiskGateBanner`, and `ThesisDialog`. Production Vite bundle uses manual vendor chunk splitting (`charts`, `ui-primitives`, `icons-motion`, `react-vendor`).

## 7. Known Near-Term Constraints

- **Single-user localhost only:** No multi-user authentication; CORS targets local dev/preview origins.
- **Survivorship-bias disclosure:** Free EOD equity providers omit delisted securities; the Validation Lab explicitly flags survivorship constraints and prioritizes prospective paper-portfolio tracking.
- **Provisional discovery weights:** Initial medium-term and long-term QVM scoring weights are explicitly marked provisional pending empirical validation.
