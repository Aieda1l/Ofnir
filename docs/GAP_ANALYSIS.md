# Ofnir — Gap Analysis (Current State vs. MVP)

**Last Updated:** 2026-11-29 (End of Milestone 0)

Evidence-backed comparison of the current repository state against the 8 acceptance criteria in `docs/MVP_SCOPE.md`.

| # | MVP Acceptance Criterion | Current State | Gap / Missing Deliverables | Target Milestone |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Zero-Cost End-to-End Ingestion & TTL Cache** | **Not Started** (providers & quotas verified in ADR-005) | Implement SQLite WAL+FTS5 store, token-bucket limiter, and SEC EDGAR (`edgartools` + XBRL), Tiingo, Finnhub, and FRED adapters with TTL cache-hit tests. | Milestone 1 (Tasks 1–2) |
| 2 | **Provider Swappability Proof** | **Not Started** (protocols specified in `ARCHITECTURE.md`) | Implement `Protocol` interfaces, enforce zero vendor-SDK imports outside `providers/` via AST/import test, and verify against mock adapters. | Milestone 1 (Task 2) |
| 3 | **Deterministic Math Integrity** | **Not Started** | Implement pure Python quant engine (ROIC, growth, margins, leverage, SBC/dilution, Reverse-DCF solver + sensitivity grid, `12m/3y/5y` scenarios) with golden-number unit tests. | Milestone 1 (Task 3) |
| 4 | **Hard Risk Veto Enforcement** | **Not Started** | Implement deterministic `CLEAR`/`CAUTION`/`VETO` gate (liquidity/coverage distress, FCF/NI divergence, dilution, going-concern FTS5 scan) and dominant above-the-fold UI banner. | Milestone 1 (Tasks 4–5) |
| 5 | **Grounded & Verified AI Output** | **Not Started** (LLM adapter design locked in ADR-008) | Implement thin `LLMClient` (`anthropic` + optional `openai`/`google-genai`), 3 specialists, adversarial Bull/Bear passes, numeric citation verifier, and `Bull vs. Bear & Forensics` UI integration. | Milestone 2 |
| 6 | **Permanent Thesis Persistence** | **Not Started** | Implement append-only `thesis_checkpoints` SQLite table, REST endpoints, and `Thesis & Audit Log` composer + immutable history view. | Milestone 1 (Tasks 1, 4, 6) |
| 7 | **UI Quality & Verification Gates (7 Stages)** | **Stage 1 Complete** (`DESIGN_BRIEF.md` locked) | Execute Stages 2–7: component audit, Tailwind v4 `@theme` design system, vertical-slice UI, Storybook core stories, Playwright inspection (`390px`/`768px`/`1440px`), `ui-reviewer` critique-and-fix, and `axe-core` audit. | Milestone 1 (Tasks 5–7) & Milestone 2 |
| 8 | **Deterministic Offline Verification Mode** | **Not Started** | Add realistic local fixture dataset (healthy ticker + forced `VETO` ticker) wired to `OFNIR_OFFLINE_FIXTURE_MODE=true` for reproducible zero-key testing and Playwright E2E. | Milestone 1 (Tasks 2, 4, 7) |

## Environment & Tooling Gaps Identified in Milestone 0

- Git repository initialized on `main` with `.gitignore` and `.env.example` (no commits yet; awaiting Milestone 1 work).
- Project-local Python (`uv`) dev tools (`pytest`, `ruff`, `pyright`) and Node (`pnpm`) verification tools (`vitest`, `eslint`, `playwright`, `@axe-core/playwright`, Storybook) must be installed inside `backend/` and `frontend/` respectively during Milestone 1 scaffolding rather than relying on stale global PATH binaries.
