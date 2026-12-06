# Ofnir - Verification & Test Plan

**Status:** Executed & Verified (Phases A-E Complete, 2026-12-06)

## 1. Verification Philosophy

No task or milestone is marked complete without concrete, observed passing command output. All financial math, point-in-time invariants, provider boundaries, risk vetoes, AI verification rules, and UI accessibility/responsiveness gates pass deterministically under `OFNIR_OFFLINE_FIXTURE_MODE=true`, with opt-in live-API checks available when `.env` credentials are supplied.

## 2. Backend Quality Gates (`backend/`)

| Gate | Verified Command (from `backend/`) | Latest Verified Result (2026-12-06) |
| :--- | :--- | :--- |
| **Format Check** | `uv run ruff format --check .` | Passed (`53 files already formatted`, exit 0) |
| **Lint Check** | `uv run ruff check .` | Passed (`All checks passed!`, exit 0) |
| **Static Typecheck** | `uv run pyright` | Passed (`0 errors, 0 warnings, 0 informations`, exit 0) |
| **Full Test Suite** | `uv run pytest -v` | Passed (`59 passed`, exit 0) |

### Verified Backend Test Modules (`backend/tests/`)

1. `test_storage.py` - SQLite WAL concurrency, schema migrations, append-only `cache_records`, and FTS5 triggers/snippets.
2. `test_providers.py` - AST provider-isolation scan, TTL cache hits, rate limits, Finnhub `/stock/candle` prohibition, and fixture provider behavior.
3. `test_phase_a_integrity.py` - Multi-form SEC ingestion, XBRL YTD-to-standalone Q1-Q4 reconstruction, 52/53-week fiscal alignment, canonical concept reconciliation, corporate-action price drift resync, PIT `as_of_date` filtering, and graceful partial degradation.
4. `test_quant.py` - Golden-value fundamentals/forensics (ROIC, Piotroski F, Beneish M, Altman Z, accruals, momentum), sector-aware valuation, Reverse-DCF bisection + sensitivity monotonicity, negative-FCF/net-cash edge cases, and Monte Carlo stability.
5. `test_risk_gate.py` - Context-aware `CLEAR` / `CAUTION` / `VETO` / `INSUFFICIENT_DATA` rules across business models, FTS5 going-concern detection, and non-overridable VETO precedence.
6. `test_discovery.py` - Liquidity/eligibility filtering, sector-relative peer ranking, medium-term vs. long-term scores, and compounder/value-trap/deterioration detectors.
7. `test_portfolio.py` - Position/sector limits, covariance shrinkage, stress/expected shortfall, sizing weights, and Buy/Hold/Watch/Reduce/Exit guidance.
8. `test_thesis.py` - Versioned immutable thesis checkpoints, retrospective-rewrite prevention, and material-event thesis health assessment.
9. `test_validation_lab.py` - Walk-forward PIT leakage prevention, 6-strategy benchmark comparisons, transaction-cost/slippage accounting, and Brier forecast calibration.
10. `test_agents.py` - Prompt-injection sanitization, 3 specialists, blind Bull/Bear passes, structured claim schemas, provider-agnostic LLM routing (`OFNIR_PRIMARY_LLM` / `OFNIR_SECONDARY_LLM`, `chatgpt2api` adapter, Gemini header auth), live payload hydration, and deterministic numerical/citation verification.
11. `test_api.py` - Full FastAPI REST + native SSE contract covering health, watchlist, streaming analysis, dossier, instant Reverse-DCF recalculation, evidence provenance, theses, discovery, portfolio, and validation endpoints.

## 3. Frontend & UI Quality Gates (`frontend/`)

| Gate | Verified Command (from `frontend/`) | Latest Verified Result (2026-12-04) |
| :--- | :--- | :--- |
| **Typecheck** | `pnpm run typecheck` (`tsc --noEmit`) | Passed (`0 errors`, exit 0) |
| **Lint** | `pnpm run lint` (`eslint .`) | Passed (`0 errors`, exit 0) |
| **Unit / Component Tests** | `pnpm run test` (`vitest run`) | Passed (`5 passed` in `src/components.test.tsx`, exit 0) |
| **Production Build** | `pnpm run build` (`tsc -b && vite build`) | Passed (`0 warnings`, chunk-split bundle, exit 0) |
| **Storybook Build** | `pnpm run build-storybook` | Passed (`storybook-static/` built, exit 0) |
| **Playwright E2E + Responsive + `axe-core`** | `pnpm exec playwright test --reporter=list` | Passed (`1/1` in `e2e/workstation.spec.ts` against live FastAPI on port `18765`, exit 0) |

### Verified UI Release Checks (Stages 5-7 of `AGENTS.md`)

1. **Responsive Overflow:** `document.documentElement.scrollWidth <= window.innerWidth` verified at `1440x900` (desktop), `768x1024` (tablet), and `390x844` (mobile) in light and dark themes.
2. **End-to-End Vertical Slice:** Discovery screening, `Cmd/Ctrl+K` palette, SSE ticker analysis, KPI strip, instant Reverse-DCF recalculation, Evidence Drawer provenance inspection, Bull/Bear verification badges, immutable Thesis Checkpoint creation + reload persistence, forced `VETO` banner dominance, Portfolio holdings CRUD, and Validation Lab walkthrough.
3. **Accessibility (`@axe-core/playwright`):** 0 serious or critical WCAG 2.2 AA violations across light and dark themes.
4. **Runtime Cleanliness:** 0 uncaught `pageerror`, 0 `console.error`, and 0 unexpected `>= 400` HTTP responses.
5. **Stage 6 Critique-and-Fix:** Visual screenshot inspection resolved acronym casing, KPI label clipping, unanalyzed watchlist badge/price formatting, mobile toast offset + mid-fade contrast, portfolio form labels, Recharts animation clipping, and 390px grid overflow.

### Verified Live Smoke Check (Opt-In `.env`)

- **Live `AAPL` End-to-End Run (2026-12-06):** `OFNIR_OFFLINE_FIXTURE_MODE=false`, `OFNIR_PRIMARY_LLM=chatgpt2api`, `OFNIR_SECONDARY_LLM=chatgpt2api` against `http://localhost:3000/v1` (`chatgpt2api:auto`). Verified `GET /api/health` active route reporting, full 4-stage SSE completion (`data_cache`, `deterministic_quant`, `hard_risk_gate: CLEAR`, `qualitative_agents`, `dossier_ready`), all 5 roles assigned to `chatgpt2api:auto`, and deterministic claim verification (`42` claims, `all_citations_valid: true`, `has_numeric_mismatch: false`).
