# Ofnir

> Local-first, evidence-driven AI equity research and investment intelligence workstation built for medium-term (3-12 months) and long-term (1-10 years) investing on a **$0/month** financial data stack.

Ofnir separates **deterministic financial math** from **qualitative LLM reasoning**. Every financial metric, quarterly XBRL reconstruction, Reverse-DCF solution, risk veto, discovery rank, portfolio stress test, and walk-forward benchmark is computed deterministically in Python against point-in-time SQLite records. Language models are restricted to grounded filing analysis and blind Bull/Bear debate, with every structured claim checked against deterministic ground truth and immutable source provenance.

---

## Table of Contents

- [Key Capabilities](#key-capabilities)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [API Surface](#api-surface)
- [Verification & Testing](#verification--testing)
- [Repository Structure](#repository-structure)
- [Documentation](#documentation)
- [Disclaimer](#disclaimer)

---

## Key Capabilities

| Domain | Capabilities |
| :--- | :--- |
| **Point-in-Time Data & Storage** | Append-only SQLite (`WAL` + `FTS5` + `JSON1`) provenance cache; multi-form SEC EDGAR ingestion (`10-K`, `10-Q`, `8-K`, amendments, `Form 4`, `DEF 14A`, `SC 13D/13G`, `20-F`/`6-K`); YTD-to-standalone `Q1`-`Q4` XBRL reconstruction; split/dividend-verified Tiingo EOD prices; Finnhub quotes & news; FRED/ALFRED vintage macro series. |
| **Deterministic Quant & Valuation** | Accounting quality & forensics (ROIC, accruals, Piotroski F-score, Beneish M-score, Altman Z-score), momentum & drawdown math, sector-aware valuation models (operating, software, bank, REIT, distressed), Reverse-DCF bisection with instant interactive recalculation, sensitivity grids, and Monte Carlo scenario ranges. |
| **Non-Overridable Hard Risk Gate** | Context-aware `CLEAR` / `CAUTION` / `VETO` / `INSUFFICIENT_DATA` rules tailored by business model plus FTS5 filing scans for going-concern and material-weakness red flags. Missing data never defaults to `CLEAR`, and a `VETO` cannot be overridden by upside or narrative. |
| **Opportunity Discovery** | Broad-universe eligibility & liquidity filtering, peer-relative Quality/Value/Momentum (QVM) scoring, separate medium-term and long-term rankings, and compounder, value-trap, and quality-deterioration detectors. |
| **Portfolio & Thesis Intelligence** | Holdings concentration limits, shrunk covariance & stress/expected-shortfall analysis, position sizing and Buy/Hold/Watch/Reduce/Exit guidance, plus immutable versioned investment theses with automated material-event health tracking. |
| **Validation Lab** | Point-in-time walk-forward testing across 6 competing benchmark strategies, transaction-cost & slippage accounting, prospective paper-portfolio ledger, Brier forecast calibration, and explicit survivorship-bias disclosures. |
| **Grounded AI Research** | Prompt-injection sanitization for untrusted filings/news, 3 specialist analysts (`fundamental_footnote`, `forensic_auditor`, `industry_moat`), blind adversarial Bull/Bear debate, provider-agnostic routing, and deterministic citation/numeric verification. |
| **Workstation UI** | Nordic Editorial Quant Desk web app (`Discovery`, `Dossier`, `Portfolio`, `Validation`) with `Cmd/Ctrl+K` command palette, real-time SSE pipeline progress, interactive Reverse-DCF sliders, slide-over Evidence Drawer, light/dark themes, and WCAG 2.2 AA accessibility. |

---

## Architecture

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

### Core Architectural Boundaries

1. **Zero Vendor SDK Leakage:** Only `backend/ofnir/providers/` performs outbound HTTP calls or imports `edgartools`. All analytical, storage, agent, and API layers are strictly isolated and enforced via automated AST import tests.
2. **Deterministic Math Only:** LLMs never perform valuation, forensic, risk, or portfolio arithmetic.
3. **Point-in-Time Integrity:** Every external payload is stored append-only with `cache_record_id`, `as_of_date`, `filed_at`, `retrieved_at`, and `content_hash`. Historical queries filter strictly on public filing/vintage timestamps.
4. **Offline-First Verification:** Setting `OFNIR_OFFLINE_FIXTURE_MODE=true` seeds an 8-ticker multi-sector fixture universe (`MSFT`, `VETO`, `ACME`, `NOVA`, `JPMX`, `OXYZ`, `UTIL`, `CYCL`) so tests, Storybook, and Playwright run deterministically with zero external API keys.

---

## Tech Stack

- **Backend:** Python 3.13+, `uv`, FastAPI (`EventSourceResponse` native SSE), Pydantic v2, `httpx`, `edgartools`, SQLite (`WAL` + `FTS5` + `JSON1`), Ruff, Pyright, Pytest
- **Frontend:** Vite 6, React 19, TypeScript 5.7, Tailwind CSS v4, Radix UI, Recharts v3, `cmdk`, Sonner, Motion, Lucide, Vitest, Storybook, Playwright, `@axe-core/playwright`
- **Free Financial Data (`$0/mo`):** SEC EDGAR, Tiingo (EOD prices & corporate actions), Finnhub (`/quote` & `/company-news`), FRED / ALFRED (macro vintages)
- **LLM Providers (Pluggable):** Anthropic, OpenAI, Google Gemini, self-hosted `chatgpt2api` proxy, local OpenAI-compatible servers (Ollama / LM Studio / llama.cpp), or deterministic offline client

---

## Quick Start

### Prerequisites

- **Python 3.13+** and [`uv`](https://docs.astral.sh/uv/)
- **Node.js 22+** and [`pnpm`](https://pnpm.io/)

### 1. Configure Environment

```powershell
copy .env.example .env
```

- **Zero-key offline mode:** Set `OFNIR_OFFLINE_FIXTURE_MODE=true` in `.env` to explore the full workstation using the built-in 8-ticker fixture universe.
- **Live free-data mode:** Set `OFNIR_OFFLINE_FIXTURE_MODE=false` and fill in the free API credentials listed in [Configuration](#configuration).

### 2. Start the Backend

```powershell
cd backend
uv sync
uv run uvicorn ofnir.api.app:app --host 127.0.0.1 --port 8000
```

### 3. Start the Frontend

**Development server (hot reload with `/api` proxy):**

```powershell
cd frontend
pnpm install
pnpm run dev
```

**Single-port local production mode:**

```powershell
cd frontend
pnpm install
pnpm run build
```

When `frontend/dist/` exists, FastAPI automatically serves both `/api/*` and the built SPA at `http://127.0.0.1:8000`.

---

## Configuration

All configuration lives in `.env` (gitignored; template in `.env.example`).

### Runtime & Free Financial Data

| Variable | Required for Live Mode | Description |
| :--- | :---: | :--- |
| `OFNIR_DB_PATH` | Optional | SQLite database path (default: `data/ofnir.db`). |
| `OFNIR_OFFLINE_FIXTURE_MODE` | Optional | `true` uses deterministic offline fixtures; `false` uses live providers. |
| `OFNIR_SEC_USER_AGENT` | Yes | Descriptive User-Agent required by SEC EDGAR (e.g. `OfnirResearch/0.1 you@example.com`). |
| `FRED_API_KEY` | Yes | Free 32-char FRED/ALFRED API key. |
| `TIINGO_API_KEY` | Yes | Free personal Tiingo token for EOD prices & corporate actions. |
| `FINNHUB_API_KEY` | Yes | Free personal Finnhub key for quotes & company news. |

### LLM Providers & Routing

Configure one or more providers. If none are configured (or in offline mode), Ofnir falls back to `DeterministicOfflineLLMClient`.

| Variable | Description |
| :--- | :--- |
| `OFNIR_PRIMARY_LLM` | Primary provider for specialists and Bull case: `auto` \| `anthropic` \| `openai` \| `gemini` \| `chatgpt2api` \| `local_llm` \| `offline`. |
| `OFNIR_SECONDARY_LLM` | Secondary provider for Bear case: `auto` \| `same` \| `anthropic` \| `openai` \| `gemini` \| `chatgpt2api` \| `local_llm` \| `offline`. Pinning `same` or a specific provider prevents OS-level env vars from taking over the Bear pass. |
| `ANTHROPIC_API_KEY` | Anthropic API key. |
| `OPENAI_API_KEY` | OpenAI API key. |
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Google Gemini API key (sent via `x-goog-api-key` header) and model (default: `gemini-3.5-flash-lite`). |
| `CHATGPT2API_BASE_URL` / `CHATGPT2API_API_KEY` / `CHATGPT2API_MODEL` / `CHATGPT2API_THINKING_EFFORT` | Self-hosted `chatgpt2api` OpenAI-compatible proxy settings (e.g. `http://localhost:3000/v1`, model `auto`). |
| `OFNIR_LOCAL_LLM_BASE_URL` / `OFNIR_LOCAL_LLM_MODEL` | Local OpenAI-compatible server (Ollama, LM Studio, llama.cpp). |

### Verifying Active LLM Routing

- **`GET /api/health`** returns `offline_fixture_mode`, `providers_configured`, `primary_llm`, and `secondary_llm`.
- **`GET /api/tickers/{symbol}/dossier`** includes `qualitative.route_assignments` showing the exact `provider_name`, `model`, and `is_offline_deterministic` flag for every specialist, Bull, and Bear call.

---

## API Surface

| Endpoint | Purpose |
| :--- | :--- |
| `GET /api/health` | Service health, DB schema status, provider availability, and active primary/secondary LLM routes. |
| `GET /api/watchlist` | Tracked securities with latest price, risk status, and last run timestamp. |
| `POST /api/tickers/{symbol}/analyze` | Native FastAPI SSE stream (`data_cache`, `deterministic_quant`, `hard_risk_gate`, `qualitative_agents`, `dossier_ready`). |
| `GET /api/tickers/{symbol}/dossier` | Persisted research dossier, valuation, risk gate, claims, verification, and freshness metadata. |
| `POST /api/tickers/{symbol}/recalculate` | Zero-network deterministic Reverse-DCF & scenario recalculation for custom assumptions. |
| `GET /api/evidence/{cache_record_id}` | Raw source provenance metadata and filing excerpts for the Evidence Drawer. |
| `GET/POST /api/tickers/{symbol}/theses` | Immutable versioned thesis checkpoints and automated thesis health evaluation. |
| `GET/POST /api/discovery/screen` | Universe screening, medium/long-term rankings, and compounder/trap detectors. |
| `GET/POST/DELETE /api/portfolio*` | Holdings CRUD, concentration/covariance/stress analytics, and sizing actions. |
| `GET/POST /api/validation/*` | 6-strategy walk-forward lab, experiment ledger, and Brier forecast calibration. |

---

## Verification & Testing

### Backend (`backend/`)

```powershell
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest -v
```

### Frontend (`frontend/`)

```powershell
pnpm run typecheck
pnpm run lint
pnpm run test
pnpm run build
pnpm run build-storybook
pnpm exec playwright test --reporter=list
```

---

## Repository Structure

```text
ofnir/
??? AGENTS.md                 # Harness orchestration contract & UI workflow
??? .env.example              # Environment configuration template
??? backend/
?   ??? pyproject.toml        # Python 3.13 / uv dependencies & lint/typecheck config
?   ??? ofnir/                # Core packages: providers, storage, quant, risk, discovery,
?   ?                         # portfolio, thesis, validation, llm, agents, api
?   ??? tests/                # 11 pytest modules (59 tests covering Phases A-E)
??? frontend/
?   ??? src/                  # React 19 views, dossier tabs, components & Storybook stories
?   ??? e2e/                  # Playwright responsive & WCAG 2.2 AA axe-core specs
??? docs/                     # Durable architecture, ADRs, roadmap, test plan & state
```

---

## Documentation

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) ? Implemented architecture, boundaries, SQLite schema, and API surface
- [`docs/DECISIONS.md`](docs/DECISIONS.md) ? Append-only architectural decision log (`ADR-001` through `ADR-013`)
- [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) ? Current verified milestone status and operational notes
- [`docs/TEST_PLAN.md`](docs/TEST_PLAN.md) ? Verification gates, commands, and latest verified results
- [`docs/ROADMAP.md`](docs/ROADMAP.md) & [`docs/BACKLOG.md`](docs/BACKLOG.md) ? Completed phases and deferred enhancements

---

## Disclaimer

Ofnir is a personal investment research and decision-support tool. Nothing produced by this software constitutes investment, financial, legal, or tax advice. Always verify primary filings and make independent investment decisions.
