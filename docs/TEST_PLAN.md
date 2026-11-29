# Ofnir — Verification & Test Plan

**Status:** Active (Locked in Milestone 0, 2026-11-29; commands will be verified verbatim as `backend/` and `frontend/` are scaffolded in Milestone 1)

## 1. Verification Philosophy

No task or milestone is marked complete without concrete, observed passing command output. All financial math, risk vetoes, provider boundaries, and UI accessibility/responsiveness gates must pass deterministically in offline fixture mode (`OFNIR_OFFLINE_FIXTURE_MODE=true`), supplemented by opt-in live-API smoke tests when API keys are configured in `.env`.

## 2. Backend Quality Gates (`backend/`)

| Gate | Planned Command (from `backend/`) | Pass Condition |
| :--- | :--- | :--- |
| **Unit & Integration Tests** | `uv run pytest -v` | 100% pass, zero skipped critical assertions |
| **Lint & Format** | `uv run ruff check . && uv run ruff format --check .` | 0 errors, 0 formatting diffs |
| **Static Typecheck** | `uv run pyright` | 0 errors |
| **Live Provider Smoke (Opt-In)** | `uv run pytest -m live -v` | Passes when `.env` keys are populated; proves TTL cache hit makes 0 duplicate outbound calls |

### Critical Backend Test Suites

1. **Storage & Concurrency (`tests/test_storage.py`):** Verifies SQLite `WAL` mode active, concurrent read/write safety on Windows, append-only `cache_records` provenance (`source`, `as_of_date`, `retrieved_at`), and real-time `FTS5` `snippet()` indexing over `filing_chunks`.
2. **Provider Boundary & Rate Limiting (`tests/test_providers.py`):** AST/import scan asserting zero imports of `edgar`, `anthropic`, `openai`, `google.genai`, or raw `httpx` inside `quant/`, `risk/`, or `api/`; verifies TTL cache hits perform 0 external calls; verifies SEC EDGAR XBRL preserves `filed_at` dates without look-ahead overwrite; verifies Finnhub adapter never calls `/stock/candle`.
3. **Deterministic Quant Math (`tests/test_quant.py`):** Golden-value tests for ROIC, operating/FCF margins, CAGR, net debt/EBITDA, interest coverage, SBC/dilution, Reverse-DCF implied growth solver (including negative-FCF / net-cash edge cases), sensitivity grid monotonicity, and `12m/3y/5y` probability-weighted scenario math.
4. **Hard Risk Gate (`tests/test_risk_gate.py`):** Proves `VETO` trips on solvency distress, severe coverage collapse, extreme FCF-vs-NI divergence, severe share dilution, or going-concern disclosure in cached filings—and overrides high valuation upside.
5. **API & SSE Contract (`tests/test_api.py`):** Tests `/api/health`, `/api/watchlist`, SSE stage events on `POST /api/tickers/{symbol}/analyze`, `GET /api/tickers/{symbol}/dossier`, instant `POST /api/tickers/{symbol}/recalculate`, `GET /api/evidence/{cache_record_id}`, and immutable `POST/GET /api/tickers/{symbol}/theses`.
6. **[Milestone 2] LLM Structured Outputs & Citation Verifier (`tests/test_llm_verifier.py`):** Verifies strict Pydantic schema validation, prompt-caching prefix stability, heterogeneous Bull/Bear provider routing, and deterministic flagging of mismatched/hallucinated figures.

## 3. Frontend & UI Quality Gates (`frontend/`)

| Gate | Planned Command (from `frontend/`) | Pass Condition |
| :--- | :--- | :--- |
| **Typecheck** | `pnpm exec tsc --noEmit` | 0 TypeScript errors |
| **Lint** | `pnpm lint` | 0 ESLint errors |
| **Unit / Component Tests** | `pnpm test` (`vitest run`) | 100% pass across quant controls, risk banner, citation drawer, and thesis form |
| **Production Build** | `pnpm build` | Clean Vite production bundle with 0 build warnings/errors |
| **Storybook Build** | `pnpm build-storybook` | Clean build covering `RiskGateBanner`, `KpiStrip`, `EvidenceDrawer` states (`loading`/`empty`/`error`/`veto`/`clear`) |
| **Playwright E2E + Responsive + `axe-core`** | `pnpm test:e2e` | Passes across `390x844` (mobile), `768x1024` (tablet), and `1440x900` (desktop) in light & dark modes |

### Critical UI Release Checks (Stages 5–7 of `AGENTS.md`)

1. **Viewport & Overflow Check:** Programmatic assertion `document.documentElement.scrollWidth <= window.innerWidth` plus visual screenshot inspection at `390x844`, `768x1024`, and `1440x900` (light & dark).
2. **Critical User Path E2E:** Launch in offline fixture mode -> open `Cmd+K` / quick analyze -> analyze healthy ticker -> inspect KPI strip & tabular alignment -> adjust Reverse-DCF slider and verify immediate recalculation -> click provenance badge to open Evidence Drawer and inspect `cache_record_id` + excerpt -> save a Thesis Checkpoint -> reload page and confirm immutable persistence -> switch to forced `VETO` fixture ticker and verify unmissable above-the-fold `VETO` banner.
3. **Accessibility (`@axe-core/playwright`):** **Zero critical or serious WCAG 2.2 AA violations** across light and dark themes, including tabs, Evidence Drawer, and Thesis modal/composer.
4. **Runtime Cleanliness:** Zero uncaught `pageerror` exceptions, zero `console.error` logs, and zero unexpected `>= 400` network responses during the happy-path walkthrough.
5. **Independent Review:** Separate fresh `reviewer` (Spec pass + Quality pass), `ui-reviewer` (visual/UX critique + re-verification after fixes), and `verifier` (full gate execution) before marking a milestone complete.
