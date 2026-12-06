# Ofnir Milestone 1 — Deterministic Vertical Slice & Research Workstation UI

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship an end-to-end, verifiable single-ticker equity research vertical slice on the locked $0 data stack and SQLite WAL+FTS5 store—computing deterministic financial quality metrics, Reverse-DCF implied growth/sensitivity, 12m/3y/5y scenarios, and non-overridable Hard Risk Gates (`CLEAR` / `CAUTION` / `VETO`), surfaced through the Nordic Editorial Quant Desk React 19 workstation with live sensitivity recalculation, Evidence Drawer provenance inspection, and immutable Thesis Checkpoint persistence.

**Architecture:** A single-process FastAPI (`>=0.135.0`) backend on Python 3.13 (`uv`) isolates all external $0 providers behind strict `Protocol` adapters (`backend/ofnir/providers/`) and persists append-only snapshots into SQLite (`WAL` + `FTS5` + `JSON1`). Pure Python modules (`backend/ofnir/quant/`, `backend/ofnir/risk/`) compute all valuation and risk rules deterministically with zero network/DB/LLM dependencies. A Vite + React 19 + TypeScript + Tailwind CSS v4 + Recharts v3 SPA consumes REST JSON and FastAPI native `EventSourceResponse` SSE streams, with an offline fixture mode (`OFNIR_OFFLINE_FIXTURE_MODE=true`) guaranteeing deterministic zero-key verification.

**Tech Stack:** Python 3.13, `uv`, FastAPI (`>=0.135.0`), Pydantic v2, `httpx`, `edgartools >= 6.0`, SQLite (`WAL`, `FTS5`, `JSON1`), `pytest`, `ruff`, `pyright`; Node 22, `pnpm 10`, Vite, React 19, TypeScript, Tailwind CSS v4 (`@tailwindcss/vite`), `shadcn/ui` + Radix UI, `lucide-react`, Recharts v3, `cmdk >= 1.1.0`, `sonner >= 2.0.0`, `motion >= 12.0.0`, `vitest`, Storybook (`@storybook/react-vite`), Playwright, `@axe-core/playwright`.

**Spec:** `docs/ARCHITECTURE.md`, `docs/MVP_SCOPE.md`, `docs/DESIGN_BRIEF.md`, `docs/TEST_PLAN.md`, `docs/DECISIONS.md` (ADR-001 through ADR-008).

---

## Global Constraints

- **Runtime & Tooling:** Windows 11 workstation with Git Bash, Python 3.13 + `uv`, Node 22 + `pnpm 10`. Use project-local `uv run ...` and `pnpm ...` tools only.
- **Zero Vendor SDK Leakage:** Only `backend/ofnir/providers/` may import `edgar` (`edgartools`) or issue external financial HTTP calls. `backend/ofnir/quant/` and `backend/ofnir/risk/` must have zero network, zero database, and zero LLM imports.
- **Verified $0 Provider Rules:** SEC EDGAR requires `OFNIR_SEC_USER_AGENT` and client-side rate limiting `<= 8 req/sec`. Tiingo uses incremental `startDate` delta fetches (`<= 45 req/hr`). Finnhub uses `/company-news` and `/quote` only and must NEVER call `/stock/candle`. FRED/ALFRED stays `<= 100 req/min`. FMP Free and Stooq are excluded.
- **Append-Only Provenance:** Every cached payload carries immutable `cache_record_id`, `source`, `as_of_date`, `filed_at` (when applicable), `retrieved_at` (UTC ISO-8601), `ttl_seconds`, and `content_hash`. Re-running within TTL makes zero outbound API calls.
- **Deterministic Math & Non-Overridable Veto:** 100% of financial ratios, Reverse-DCF implied growth, sensitivity grids, scenario expected returns, and risk gate statuses are deterministic Python. A tripped Hard Risk Gate `VETO` overrides upside valuation in both API and UI.
- **Offline Fixture Mode:** `OFNIR_OFFLINE_FIXTURE_MODE=true` seeds realistic local snapshots for `MSFT` (healthy `CLEAR` benchmark) and `VETO` (deliberate distressed `VETO` stress-test ticker) so the entire backend and Playwright E2E suite run with zero external API keys.
- **Milestone 1 Scope Boundary:** Stage 3–4 LLM Qualitative Specialists, Adversarial Bull/Bear Debate, and Numeric Citation Verifier are Milestone 2. In Milestone 1, the `Bull vs. Bear & Forensics` tab renders deterministic forensic flags from the Hard Risk Gate plus a clear Milestone 2 status card.
- **UI & Accessibility Bar:** Nordic Editorial Quant Desk aesthetic (`#F8F9FA` light / `#0B0F14` dark), Tailwind v4 `@theme` semantic tokens, `.tabular-nums` on every financial figure, `lucide-react` icons only (no emojis), `prefers-reduced-motion` compliance, `>= 44x44px` mobile/tablet touch targets, zero horizontal overflow (`scrollWidth <= innerWidth`) across `390x844`, `768x1024`, and `1440x900` in light & dark modes, zero critical/serious `@axe-core/playwright` violations, and zero console/network errors on the happy path. Defer `dnd-kit`, `Embla Carousel`, and `Magic UI`.

---

## Review Focus

1. **Windows SQLite concurrent read/write contention (`database is locked`):** Under simultaneous FastAPI SSE writes and UI dossier/evidence reads, SQLite must remain lock-free via WAL + `busy_timeout=5000` -> pinned in Task 1 (`test_concurrent_wal_reads_and_writes`).
2. **XBRL point-in-time look-ahead bias:** Restated facts for the same fiscal period must not silently overwrite earlier `filed_at` snapshots -> pinned in Task 2 (`test_xbrl_preserves_point_in_time_filed_dates`).
3. **Negative FCF or net-cash Reverse-DCF edge cases:** Companies with `FCF <= 0`, zero debt, or `net_cash > market_cap` must return explicit bounded/not-applicable diagnostics rather than `ZeroDivisionError` or `NaN` -> pinned in Task 3 (`test_reverse_dcf_handles_negative_fcf_and_net_cash`).
4. **Valuation optimism masking a Hard Risk Gate `VETO`:** A ticker with strong upside scenarios AND a tripped solvency/dilution/going-concern rule must still return top-level `status == "VETO"` and render an unmissable above-the-fold banner -> pinned in Task 4 (`test_veto_overrides_high_upside_valuation`) and Task 5 (`RiskGateBanner.test.tsx`).
5. **Mobile overflow, contrast, and keyboard trap regressions:** The `390x844` mobile layout, `Cmd+K` palette, and `EvidenceDrawer` must have zero horizontal overflow, full keyboard Escape/Tab focus management, and zero critical/serious `axe-core` violations in light & dark modes -> pinned in Task 7 (`frontend/e2e/dossier.spec.ts`).

---

## Parallelism & File Ownership Map

Execute tasks sequentially (`1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7`) via `subagent-driven-development` so each task's contracts are verified and reviewed before the next task consumes them. File ownership is disjoint per task:

- **Task 1:** `backend/pyproject.toml`, `backend/ofnir/__init__.py`, `backend/ofnir/config.py`, `backend/ofnir/storage/*`, `backend/tests/test_storage.py`
- **Task 2:** `backend/ofnir/providers/*`, `backend/tests/test_providers.py`
- **Task 3:** `backend/ofnir/quant/*`, `backend/tests/test_quant.py`
- **Task 4:** `backend/ofnir/risk/*`, `backend/ofnir/api/*`, `backend/tests/test_risk_gate.py`, `backend/tests/test_api.py`
- **Task 5:** `frontend/*` scaffold, `frontend/src/styles/*`, `frontend/src/types/*`, `frontend/src/lib/*`, `frontend/src/components/shell/*`, `frontend/src/components/dossier/RiskGateBanner*`, `frontend/src/components/dossier/KpiStrip*`, `frontend/.storybook/*`
- **Task 6:** `frontend/src/components/dossier/*Tab.tsx`, `EvidenceDrawer*`, `PipelineStepper.tsx`, `frontend/src/App.tsx`, `frontend/src/components/__tests__/DossierWorkflow.test.tsx`
- **Task 7:** `frontend/playwright.config.ts`, `frontend/e2e/dossier.spec.ts`, targeted UI polish fixes from `ui-reviewer`, `docs/TEST_PLAN.md` verified command sync.

---

### Task 1: Backend Workspace Scaffold & SQLite WAL/FTS5 Store

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/ofnir/__init__.py`
- Create: `backend/ofnir/config.py`
- Create: `backend/ofnir/storage/__init__.py`
- Create: `backend/ofnir/storage/db.py`
- Create: `backend/ofnir/storage/models.py`
- Create: `backend/ofnir/storage/repository.py`
- Test: `backend/tests/test_storage.py`

**Interfaces:**
- Consumes: `.env.example` environment variable names (`OFNIR_DB_PATH`, `OFNIR_OFFLINE_FIXTURE_MODE`, `OFNIR_SEC_USER_AGENT`, `FRED_API_KEY`, `TIINGO_API_KEY`, `FINNHUB_API_KEY`).
- Produces:
  - `Settings` (Pydantic `BaseSettings`) and `get_settings() -> Settings` in `ofnir/config.py`.
  - `init_db(db_path: Path) -> sqlite3.Connection` and `get_connection(db_path: Path) -> sqlite3.Connection` in `ofnir/storage/db.py` configuring `PRAGMA journal_mode=WAL`, `busy_timeout=5000`, `synchronous=NORMAL`, `foreign_keys=ON` and creating tables `cache_records`, `filing_chunks`, `filing_chunks_fts` (FTS5 + sync triggers), `financial_facts`, `price_bars`, `macro_observations`, `dossier_runs`, `thesis_checkpoints`.
  - Domain Pydantic models in `ofnir/storage/models.py`: `CacheRecord`, `FilingChunk`, `FinancialFact`, `PriceBar`, `MacroObservation`, `DossierRunRecord`, `ThesisCheckpointCreate`, `ThesisCheckpoint`.
  - `StorageRepository(db_path: Path)` in `ofnir/storage/repository.py` with methods:
    - `append_cache_record(record: CacheRecord) -> str`
    - `get_latest_fresh_cache(ticker: str, provider: str, record_type: str, now_utc: datetime | None = None) -> CacheRecord | None`
    - `get_cache_record(cache_record_id: str) -> CacheRecord | None`
    - `insert_filing_chunks(chunks: list[FilingChunk]) -> int`
    - `search_filing_chunks(ticker: str, query: str, limit: int = 10) -> list[dict[str, Any]]`
    - `get_chunks_by_cache_record(cache_record_id: str) -> list[FilingChunk]`
    - `upsert_financial_facts(facts: list[FinancialFact]) -> int` (keyed by `(ticker, metric, fiscal_year, fiscal_period, filed_at, accession_no)` — never overwrites an older `filed_at`)
    - `get_financial_facts(ticker: str) -> list[FinancialFact]`
    - `upsert_price_bars(bars: list[PriceBar]) -> int`
    - `get_price_bars(ticker: str) -> list[PriceBar]`
    - `upsert_macro_observations(obs: list[MacroObservation]) -> int`
    - `get_macro_observations(series_id: str) -> list[MacroObservation]`
    - `save_dossier_run(run: DossierRunRecord) -> str`
    - `get_latest_dossier_run(ticker: str) -> DossierRunRecord | None`
    - `list_watchlist_runs() -> list[DossierRunRecord]`
    - `create_thesis_checkpoint(thesis: ThesisCheckpointCreate) -> ThesisCheckpoint`
    - `list_thesis_checkpoints(ticker: str) -> list[ThesisCheckpoint]`

- [ ] **Step 1: Scaffold `backend/pyproject.toml` and sync `uv` environment**
  Declare Python `>=3.13`, runtime deps (`fastapi>=0.135.0`, `uvicorn[standard]`, `pydantic>=2.10`, `pydantic-settings>=2.7`, `httpx>=0.28`, `edgartools>=6.0`, `python-dotenv`), and dev deps (`pytest`, `pytest-asyncio`, `ruff`, `pyright`). Configure `[tool.ruff]` and `[tool.pyright]` (standard mode). Run `cd backend && uv sync`.
- [ ] **Step 2: Write failing storage tests in `backend/tests/test_storage.py`**
  Include tests: `test_wal_mode_and_schema_initialized`, `test_append_only_cache_record_and_ttl_lookup`, `test_fts5_filing_chunk_search_and_snippet`, `test_concurrent_wal_reads_and_writes` (spawns reader/writer threads verifying zero `database is locked` errors), and `test_thesis_checkpoint_immutable_persistence`.
- [ ] **Step 3: Run `cd backend && uv run pytest tests/test_storage.py -v` and confirm RED**
  Expected: FAIL (`ModuleNotFoundError: No module named 'ofnir'`).
- [ ] **Step 4: Implement `config.py`, `storage/db.py`, `storage/models.py`, and `storage/repository.py`**
  Keep `cache_records` and `thesis_checkpoints` strictly append-only; sync `filing_chunks_fts` via SQLite `AFTER INSERT/DELETE/UPDATE` triggers; return `snippet(filing_chunks_fts, 2, '<mark>', '</mark>', '...', 24)` on FTS5 queries.
- [ ] **Step 5: Run verification gates**
  Run: `cd backend && uv run pytest tests/test_storage.py -v && uv run ruff check . && uv run pyright`
  Expected: 100% PASS, 0 lint errors, 0 type errors.
- [ ] **Step 6: Commit**
  `git add backend/ && git commit -m "feat(backend): scaffold uv project and SQLite WAL+FTS5 append-only store"`

---

### Task 2: Provider Adapter Layer ($0 Feeds), Rate Limiter & Offline Fixtures

**Files:**
- Create: `backend/ofnir/providers/__init__.py`
- Create: `backend/ofnir/providers/protocols.py`
- Create: `backend/ofnir/providers/rate_limit.py`
- Create: `backend/ofnir/providers/sec_edgar.py`
- Create: `backend/ofnir/providers/tiingo.py`
- Create: `backend/ofnir/providers/finnhub.py`
- Create: `backend/ofnir/providers/fred.py`
- Create: `backend/ofnir/providers/fixtures.py`
- Create: `backend/ofnir/providers/service.py`
- Test: `backend/tests/test_providers.py`

**Interfaces:**
- Consumes: `Settings`, `StorageRepository`, and storage models from Task 1.
- Produces:
  - Strict `typing.Protocol` interfaces in `ofnir/providers/protocols.py`: `FilingsProvider`, `FundamentalsProvider`, `PriceProvider`, `NewsProvider`, `MacroProvider` + canonical DTOs `IngestionBundle`, `NewsItem`, `ProviderFreshness`.
  - `TokenBucketRateLimiter(rate_per_sec: float, capacity: float)` in `ofnir/providers/rate_limit.py`.
  - Live adapters: `SecEdgarProvider` (shared `<= 8 req/sec` bucket, mandatory `OFNIR_SEC_USER_AGENT`, `edgartools` + `data.sec.gov/api/xbrl/companyfacts` preserving `accn` and `filed_at`), `TiingoPriceProvider` (`<= 45 req/hr`, incremental `startDate` delta fetch), `FinnhubNewsProvider` (`/company-news` & `/quote` ONLY — raises `ValueError` if any path attempts `/stock/candle`), `FredMacroProvider` (`<= 100 req/min`, default series `DGS10`, `FEDFUNDS`, `CPIAUCSL` with ALFRED `realtime_start`/`realtime_end`).
  - Offline fixture adapters in `ofnir/providers/fixtures.py`: realistic 5-year financials, daily price bars, 10-K filing chunks (with real section titles), Finnhub news, and FRED `DGS10` for `MSFT` (healthy `CLEAR`) and `VETO` (distressed going-concern + negative FCF + extreme dilution + weak interest coverage).
  - `DataIngestionService(repo: StorageRepository, settings: Settings, ...)` with `ingest_ticker(ticker: str, force_refresh: bool = False) -> IngestionBundle` that checks SQLite TTL cache before invoking any provider.

- [ ] **Step 1: Write failing provider & boundary tests in `backend/tests/test_providers.py`**
  Include tests:
  - `test_zero_vendor_sdk_imports_outside_providers` (AST scan over `ofnir/` outside `providers/` forbidding `edgar`, `httpx`, `anthropic`, `openai`, `google.genai`).
  - `test_ttl_cache_hit_makes_zero_outbound_calls` (with mocked provider call counter).
  - `test_xbrl_preserves_point_in_time_filed_dates` (inserting two filings for FY2024 with distinct `filed_at` keeps both snapshots instead of silently overwriting).
  - `test_finnhub_forbids_paid_candle_endpoint`.
  - `test_sec_edgar_requires_user_agent`.
  - `test_offline_fixture_ingestion_seeds_msft_and_veto_with_fts5_chunks`.
- [ ] **Step 2: Run `cd backend && uv run pytest tests/test_providers.py -v` and confirm RED**
- [ ] **Step 3: Implement protocols, rate limiter, live adapters, offline fixtures, and `DataIngestionService`**
- [ ] **Step 4: Run verification gates**
  Run: `cd backend && uv run pytest tests/test_storage.py tests/test_providers.py -v && uv run ruff check . && uv run pyright`
  Expected: 100% PASS, 0 lint/type errors.
- [ ] **Step 5: Commit**
  `git add backend/ && git commit -m "feat(providers): add strict $0 provider adapters, rate limiting, and offline fixtures"`

---

### Task 3: Deterministic Quant Engine & Reverse-DCF

**Files:**
- Create: `backend/ofnir/quant/__init__.py`
- Create: `backend/ofnir/quant/metrics.py`
- Create: `backend/ofnir/quant/reverse_dcf.py`
- Create: `backend/ofnir/quant/scenarios.py`
- Create: `backend/ofnir/quant/engine.py`
- Test: `backend/tests/test_quant.py`

**Interfaces:**
- Consumes: `FinancialFact`, `PriceBar`, `MacroObservation` (pure data models — zero DB/network/LLM imports).
- Produces:
  - `QualityMetrics`, `HistoricalPoint`, `ReverseDcfInputs`, `ReverseDcfResult`, `SensitivityCell`, `ScenarioCase`, `HorizonScenarioSet`, `QuantSnapshot` (Pydantic v2 models).
  - `compute_quality_metrics(facts: list[FinancialFact], latest_price: float, shares_out: float) -> QualityMetrics` (revenue 3y/5y CAGR, FCF 3y/5y CAGR, operating margin, FCF margin, ROIC, FCF yield, net debt / EBITDA, interest coverage, SBC % of revenue, 3y share dilution CAGR, FCF / net income ratio).
  - `solve_reverse_dcf(market_cap: float, net_debt: float, base_fcf: float, inputs: ReverseDcfInputs) -> ReverseDcfResult` (bisection solver for market-implied 5y FCF growth rate + 5x5 sensitivity matrix over discount rate × terminal multiple; gracefully returns `status="not_applicable"` with explanation when `base_fcf <= 0` or `enterprise_value <= 0`).
  - `compute_multi_horizon_scenarios(current_price: float, base_fcf_per_share: float, inputs: ReverseDcfInputs) -> list[HorizonScenarioSet]` (`12m`, `3y`, `5y` Bull/Base/Bear probability-weighted expected prices and CAGR).
  - `run_quant_engine(facts: list[FinancialFact], prices: list[PriceBar], macro: list[MacroObservation], overrides: ReverseDcfInputs | None = None) -> QuantSnapshot`.

- [ ] **Step 1: Write failing golden-number tests in `backend/tests/test_quant.py`**
  Include tests: `test_quality_metrics_golden_values`, `test_reverse_dcf_implied_growth_solver_accuracy`, `test_reverse_dcf_sensitivity_matrix_monotonicity`, `test_reverse_dcf_handles_negative_fcf_and_net_cash`, `test_multi_horizon_scenarios_probability_weighting`, and `test_quant_module_has_zero_io_or_llm_imports`.
- [ ] **Step 2: Run `cd backend && uv run pytest tests/test_quant.py -v` and confirm RED**
- [ ] **Step 3: Implement `metrics.py`, `reverse_dcf.py`, `scenarios.py`, and `engine.py`**
  Default discount rate anchors to cached FRED `DGS10` risk-free rate + 5.0% equity risk premium when available (fallback 9.5%).
- [ ] **Step 4: Run verification gates**
  Run: `cd backend && uv run pytest tests/test_quant.py -v && uv run ruff check . && uv run pyright`
  Expected: 100% PASS, 0 lint/type errors.
- [ ] **Step 5: Commit**
  `git add backend/ && git commit -m "feat(quant): add deterministic financial metrics, Reverse-DCF solver, and scenario math"`

---

### Task 4: Hard Risk Gate & FastAPI Native SSE + REST API

**Files:**
- Create: `backend/ofnir/risk/__init__.py`
- Create: `backend/ofnir/risk/gate.py`
- Create: `backend/ofnir/api/__init__.py`
- Create: `backend/ofnir/api/schemas.py`
- Create: `backend/ofnir/api/routes.py`
- Create: `backend/ofnir/api/app.py`
- Test: `backend/tests/test_risk_gate.py`
- Test: `backend/tests/test_api.py`

**Interfaces:**
- Consumes: `StorageRepository` (Task 1), `DataIngestionService` (Task 2), `run_quant_engine` / `QuantSnapshot` (Task 3).
- Produces:
  - `RiskFlag`, `RiskGateResult` (`status: Literal["CLEAR", "CAUTION", "VETO"]`, `flags: list[RiskFlag]`, `summary: str`, `overrides_valuation: bool`) and `evaluate_hard_risk_gate(quant: QuantSnapshot, filing_chunks: list[FilingChunk]) -> RiskGateResult` in `ofnir/risk/gate.py`.
    - Deterministic `VETO` rules: (a) going-concern language detected in cached filing chunks (citing `cache_record_id`), (b) interest coverage `< 1.5x` with net debt / EBITDA `> 4.5x`, (c) severe annual share dilution `> 8.0%` CAGR, (d) severe cash-flow divergence (`FCF / Net Income < 0.35` with positive net income over multi-year window).
    - Deterministic `CAUTION` rules: elevated leverage (`Net Debt / EBITDA > 3.0x`), moderate dilution (`> 3.5%`), or SBC `> 12%` of revenue.
  - FastAPI app factory `create_app(settings: Settings | None = None) -> FastAPI` in `ofnir/api/app.py` with CORS for `http://localhost:5173` and `http://127.0.0.1:5173`.
  - REST + SSE endpoints in `ofnir/api/routes.py`:
    - `GET /api/health`
    - `GET /api/watchlist`
    - `POST /api/tickers/{symbol}/analyze` (streams `stage_start`, `stage_complete`, `dossier_ready`, `error` using FastAPI native `from fastapi.sse import EventSourceResponse, ServerSentEvent`)
    - `GET /api/tickers/{symbol}/dossier`
    - `POST /api/tickers/{symbol}/recalculate` (stateless `<20ms` Reverse-DCF + scenario recalculation)
    - `GET /api/evidence/{cache_record_id}` (returns provenance + cached excerpt, optional `q` FTS5 highlight)
    - `GET /api/tickers/{symbol}/theses` & `POST /api/tickers/{symbol}/theses`

- [ ] **Step 1: Write failing tests in `backend/tests/test_risk_gate.py` and `backend/tests/test_api.py`**
  Include `test_veto_overrides_high_upside_valuation`, `test_going_concern_chunk_triggers_veto_with_citation`, `test_clear_and_caution_thresholds`, `test_sse_analyze_streams_stages_and_persists_dossier`, `test_recalculate_updates_dcf_without_external_calls`, `test_evidence_endpoint_returns_provenance_and_snippet`, and `test_thesis_checkpoint_roundtrip_immutable`.
- [ ] **Step 2: Run `cd backend && uv run pytest tests/test_risk_gate.py tests/test_api.py -v` and confirm RED**
- [ ] **Step 3: Implement `risk/gate.py`, `api/schemas.py`, `api/routes.py`, and `api/app.py`**
- [ ] **Step 4: Run full backend verification gates**
  Run: `cd backend && uv run pytest -v && uv run ruff check . && uv run ruff format --check . && uv run pyright`
  Expected: 100% PASS, 0 lint/format/type errors.
- [ ] **Step 5: Commit**
  `git add backend/ && git commit -m "feat(api): add deterministic Hard Risk Gate and FastAPI native SSE/REST endpoints"`

---

### Task 5: Frontend Audit, Tailwind v4 Design System, Core Shell & Stories (UI Stages 2–3)

**Files:**
- Create: `frontend/package.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`, `frontend/index.html`, `frontend/eslint.config.js`, `frontend/vitest.config.ts`
- Create: `frontend/src/styles/tokens.css`, `frontend/src/index.css`
- Create: `frontend/src/types/dossier.ts`, `frontend/src/lib/api.ts`, `frontend/src/lib/format.ts`
- Create: `frontend/src/components/shell/AppShell.tsx`, `frontend/src/components/shell/CommandPalette.tsx`, `frontend/src/components/shell/StickyHeader.tsx`
- Create: `frontend/src/components/dossier/RiskGateBanner.tsx`, `frontend/src/components/dossier/KpiStrip.tsx`
- Create: `frontend/.storybook/main.ts`, `frontend/.storybook/preview.ts`
- Create: `frontend/src/components/dossier/RiskGateBanner.stories.tsx`, `frontend/src/components/dossier/KpiStrip.stories.tsx`
- Test: `frontend/src/components/__tests__/RiskGateBanner.test.tsx`

**Interfaces:**
- Consumes: Backend API contract from Task 4 (`/api/health`, `/api/watchlist`, `/api/tickers/{symbol}/analyze`, `/api/tickers/{symbol}/dossier`, `/api/tickers/{symbol}/recalculate`, `/api/evidence/{cache_record_id}`, `/api/tickers/{symbol}/theses`).
- Produces:
  - Tailwind v4 `@theme` Nordic Editorial Quant Desk tokens (`#F8F9FA` canvas / `#FFFFFF` surface / `#E2E8F0` border in light; `#0B0F14` canvas / `#111827` surface / `#1F2937` border in dark; semantic emerald `#059669`/`#34D399`, crimson `#DC2626`/`#F87171`, amber `#D97706`/`#FBBF24`; `Inter` + `JetBrains Mono` with `.tabular-nums`).
  - Typed API client (`api.ts` including SSE reader for `POST /api/tickers/{symbol}/analyze`) and financial formatters (`formatCurrency`, `formatPercent`, `formatMultiple`, `formatDate`).
  - Accessible `AppShell` (skip-to-content link, collapsible left rail on tablet/drawer on mobile `min-h-dvh`, Watchlist list, `Cmd+K`/`Ctrl+K` trigger, light/dark toggle), `CommandPalette` (`cmdk >= 1.1.0`), `StickyHeader`, `RiskGateBanner` (dominant above-the-fold `VETO` with icon + uppercase label + structured reasons + clickable citation pills), and `KpiStrip`.

- [ ] **Step 1: Scaffold `frontend/` with `pnpm` and install locked Milestone 1 dependencies only**
  Install `react@^19`, `react-dom@^19`, `vite`, `@vitejs/plugin-react`, `tailwindcss@^4`, `@tailwindcss/vite`, `lucide-react`, `recharts@^3`, `cmdk@^1.1.0`, `sonner@^2.0.0`, `motion@^12.0.0`, `@radix-ui/react-tabs`, `@radix-ui/react-dialog`, `@radix-ui/react-tooltip`, `@radix-ui/react-slider`, `@radix-ui/react-switch`, plus devDeps (`typescript`, `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `jsdom`, `eslint`, `@storybook/react-vite`). Do NOT install `dnd-kit`, `embla-carousel`, or `magic-ui`.
- [ ] **Step 2: Write failing component test `frontend/src/components/__tests__/RiskGateBanner.test.tsx`**
  Assert `VETO` state renders `role="alert"`, uppercase `VETO` badge, non-color icon indicator, every reason item, and invokes `onInspectCitation(cacheRecordId)` when a citation pill is clicked; assert `CLEAR` and `CAUTION` render distinct semantic labels.
- [ ] **Step 3: Run `cd frontend && pnpm test` and confirm RED**
- [ ] **Step 4: Implement tokens, API client, `AppShell`, `CommandPalette`, `StickyHeader`, `RiskGateBanner`, `KpiStrip`, and Storybook stories**
  Configure Vite proxy `/api -> http://127.0.0.1:8000` so dev and preview talk seamlessly to FastAPI.
- [ ] **Step 5: Run verification gates**
  Run: `cd frontend && pnpm exec tsc --noEmit && pnpm lint && pnpm test && pnpm build && pnpm build-storybook`
  Expected: 0 TypeScript/ESLint errors, all Vitest tests pass, clean Vite + Storybook builds.
- [ ] **Step 6: Commit**
  `git add frontend/ && git commit -m "feat(frontend): scaffold Vite/React 19 workstation, Tailwind v4 tokens, shell, and RiskGateBanner"`

---

### Task 6: Interactive Dossier Tabs, Recharts v3 Charts, Evidence Drawer & Thesis Log (UI Stage 4)

**Files:**
- Create: `frontend/src/components/dossier/PipelineStepper.tsx`
- Create: `frontend/src/components/dossier/ExecutiveSynthesisTab.tsx`
- Create: `frontend/src/components/dossier/ValuationQuantTab.tsx`
- Create: `frontend/src/components/dossier/BullBearForensicsTab.tsx`
- Create: `frontend/src/components/dossier/ThesisAuditTab.tsx`
- Create: `frontend/src/components/dossier/EvidenceDrawer.tsx`
- Create: `frontend/src/components/dossier/EvidenceDrawer.stories.tsx`
- Modify: `frontend/src/App.tsx`, `frontend/src/main.tsx`
- Test: `frontend/src/components/__tests__/DossierWorkflow.test.tsx`

**Interfaces:**
- Consumes: Shell components, `api.ts`, `dossier.ts`, `RiskGateBanner`, `KpiStrip` from Task 5.
- Produces:
  - `PipelineStepper` showing live SSE stage progression (`Data Cache -> Deterministic Quant -> Hard Risk Gate -> Ready`) with cache-hit badges.
  - `ExecutiveSynthesisTab`: Hard Risk Gate summary, Recharts v3 probability-weighted `12m/3y/5y` Scenario BarChart (typed for Recharts v3, with accessible data table fallback and direct labels), Key Metrics table (`.tabular-nums`), and cached Finnhub News + FRED Macro strip.
  - `ValuationQuantTab`: Interactive Reverse-DCF controls (discount rate slider, terminal multiple slider, horizon toggle) calling `POST /api/tickers/{symbol}/recalculate` with instant updates, 5-year Revenue/FCF/ROIC Recharts v3 trend chart, and Sensitivity Matrix table.
  - `BullBearForensicsTab`: Deterministic Forensic Red-Flag checklist from the Hard Risk Gate with clickable citation pills + honest Milestone 2 status card explaining that qualitative LLM Bull/Bear synthesis activates in Milestone 2.
  - `ThesisAuditTab`: Immutable Thesis Checkpoint composer (`Buy`, `Watch`, `Pass / Cash`, `Avoid`, 3–5 quarterly operational KPIs, invalidation triggers, 6–12m catalyst probabilities `0–100%`) + chronological Thesis History list + `sonner` toast confirmation.
  - `EvidenceDrawer` (Radix Dialog slide-over): fetches `GET /api/evidence/{cache_record_id}` and displays `cache_record_id`, `source`, `as_of_date`, `filed_at`, `retrieved_at`, and cached filing excerpt.
  - Complete `empty`, `loading` (skeletons + stepper), `error` (graceful retry banner), and `success` states in `App.tsx`.

- [ ] **Step 1: Write failing workflow tests in `frontend/src/components/__tests__/DossierWorkflow.test.tsx`**
  Test: (a) empty state renders ticker prompt and `Cmd+K` hint, (b) loading state renders `PipelineStepper` + skeletons, (c) error state renders retry button, (d) adjusting Reverse-DCF assumption triggers `/recalculate` and updates implied growth/scenarios, (e) clicking a citation pill opens `EvidenceDrawer` with `cache_record_id` provenance, (f) submitting Thesis Checkpoint calls `POST /api/tickers/{symbol}/theses` and appends to history.
- [ ] **Step 2: Run `cd frontend && pnpm test` and confirm RED**
- [ ] **Step 3: Implement all dossier tabs, `EvidenceDrawer` + story, `PipelineStepper`, and wire `App.tsx`**
- [ ] **Step 4: Run verification gates**
  Run: `cd frontend && pnpm exec tsc --noEmit && pnpm lint && pnpm test && pnpm build && pnpm build-storybook`
  Expected: 100% PASS, 0 errors.
- [ ] **Step 5: Commit**
  `git add frontend/ && git commit -m "feat(dossier): implement interactive valuation, Recharts v3 charts, Evidence Drawer, and Thesis Log"`

---

### Task 7: Playwright Responsive Walkthrough, UI Critique-and-Fix & Quality Gates (UI Stages 5–7)

**Files:**
- Create: `frontend/playwright.config.ts`
- Create: `frontend/e2e/dossier.spec.ts`
- Modify: `frontend/package.json` (add `test:e2e` script + `@playwright/test`, `@axe-core/playwright`)
- Modify: any UI components with defects flagged by browser inspection or `ui-reviewer`
- Modify: `docs/TEST_PLAN.md` (confirm exact verified commands)

**Interfaces:**
- Consumes: Complete backend (`OFNIR_OFFLINE_FIXTURE_MODE=true`) and frontend vertical slice from Tasks 1–6.
- Produces:
  - Automated Playwright suite verifying `390x844` (mobile), `768x1024` (tablet), and `1440x900` (desktop) in both light and dark modes.
  - Captured browser screenshots for `ui-reviewer` inspection.
  - Zero horizontal overflow (`scrollWidth <= innerWidth`), zero critical/serious `@axe-core/playwright` violations, zero `pageerror`/`console.error`/unexpected `>=400` network responses.

- [ ] **Step 1: Install `@playwright/test` and `@axe-core/playwright` + Chromium browser**
  Run: `cd frontend && pnpm add -D @playwright/test @axe-core/playwright && pnpm exec playwright install chromium`
- [ ] **Step 2: Write `frontend/playwright.config.ts` and `frontend/e2e/dossier.spec.ts`**
  Configure Playwright `webServer` to launch local FastAPI (`OFNIR_OFFLINE_FIXTURE_MODE=true`) and Vite preview automatically. Test full critical path: `Cmd+K` analyze `MSFT` -> KPI strip & tabular alignment -> Reverse-DCF slider recalculation -> Evidence Drawer provenance inspection -> Thesis Checkpoint save + page reload persistence -> analyze `VETO` ticker and verify dominant above-the-fold `VETO` banner -> light/dark toggle -> overflow + `axe-core` audit across `390x844`, `768x1024`, `1440x900` -> capture screenshots.
- [ ] **Step 3: Run `cd frontend && pnpm test:e2e` and inspect screenshots**
- [ ] **Step 4: Dispatch independent `ui-reviewer` (`ecc:a11y-architect` / read-only critique) against `docs/DESIGN_BRIEF.md` and captured screenshots; fix any defects and re-run `pnpm test:e2e`**
- [ ] **Step 5: Run complete Milestone 1 verification suite (backend + frontend)**
  - `cd backend && uv run pytest -v && uv run ruff check . && uv run ruff format --check . && uv run pyright`
  - `cd frontend && pnpm exec tsc --noEmit && pnpm lint && pnpm test && pnpm build && pnpm build-storybook && pnpm test:e2e`
- [ ] **Step 6: Commit**
  `git add frontend/ docs/TEST_PLAN.md && git commit -m "test(e2e): add Playwright responsive and axe-core gates and apply UI critique fixes"`
