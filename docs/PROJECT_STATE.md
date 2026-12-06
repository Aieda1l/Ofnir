# Ofnir - Project State

- **Current Phase:** Phases A-E Complete (Full Investment Intelligence Platform & Workstation UI)
- **Status:** Complete & Verified (2026-12-06)
- **Last Verified State:**
  - **Backend (`backend/`):** `uv run ruff format --check .` (53 files formatted), `uv run ruff check .` (0 errors), `uv run pyright` (0 errors), `uv run pytest -v` (59 passed across storage, providers, Phase A integrity, quant, risk gate, discovery, portfolio, thesis, validation lab, agents/LLM routing, and FastAPI REST/SSE API).
  - **Live Smoke Check (`AAPL`, 2026-12-06):** End-to-end live run (`OFNIR_OFFLINE_FIXTURE_MODE=false`, `OFNIR_PRIMARY_LLM=chatgpt2api`, `OFNIR_SECONDARY_LLM=chatgpt2api`) completed all 4 SSE stages (`data_cache`, `deterministic_quant`, `hard_risk_gate: CLEAR`, `qualitative_agents`, `dossier_ready`), routing all 5 roles to `chatgpt2api:auto` with 42 claims (`all_citations_valid: true`, `has_numeric_mismatch: false`).
  - **Frontend (`frontend/`, verified 2026-12-04):** `pnpm run typecheck` (0 errors), `pnpm run lint` (0 errors), `pnpm run test` (5/5 passed), `pnpm run build` (0 warnings, chunk-split production bundle), `pnpm run build-storybook` (passed), `pnpm exec playwright test --reporter=list` (1/1 passed across `1440x900`, `768x1024`, and `390x844` in light & dark themes, 0 console/HTTP errors, 0 horizontal overflow, and 0 serious/critical WCAG 2.2 AA `axe-core` violations).
- **Active Plan:** None (Phases A-E complete; `docs/plans/completed/2026-11-29-milestone-1-vertical-slice.md` archived).
- **Blockers:** None

## Known Operational Constraints

- **Offline Fixture Default:** All automated verification runs deterministically under `OFNIR_OFFLINE_FIXTURE_MODE=true` using realistic 8-ticker multi-sector fixtures (`MSFT`, `VETO`, `ACME`, `NOVA`, `JPMX`, `OXYZ`, `UTIL`, `CYCL`). Live ingestion requires setting `OFNIR_SEC_USER_AGENT`, `TIINGO_API_KEY`, `FINNHUB_API_KEY`, and `FRED_API_KEY` in `.env`.
- **Explicit LLM Routing Overrides:** Configure one or more LLM providers (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `CHATGPT2API_BASE_URL`, or `OFNIR_LOCAL_LLM_BASE_URL`) and optionally pin primary and Bear providers via `OFNIR_PRIMARY_LLM` and `OFNIR_SECONDARY_LLM` (`auto | same | <provider>`). Pinning `OFNIR_SECONDARY_LLM` prevents host OS environment variables (such as a shell-level `GEMINI_API_KEY`) from taking over the Bear pass unintentionally.
- **Provisional Factor Weights & Survivorship Guardrails:** Discovery medium-term and long-term QVM weights are explicitly labeled provisional pending prospective paper-portfolio validation; free EOD feeds exclude delisted equities, so the Validation Lab surfaces explicit survivorship-bias disclosures alongside walk-forward results.

## Next Action

Ready for everyday live workstation use, prospective paper-portfolio tracking, or user-directed extensions from `docs/BACKLOG.md`.
