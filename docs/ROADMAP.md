# Ofnir — Outcome-Level Roadmap

**Status:** Active (2026-11-29)

Ordered, independently verifiable milestones leading to the full MVP (`docs/MVP_SCOPE.md`). Defer non-MVP ideas to `docs/BACKLOG.md`.

## Milestone 0 — Research Verification, Architecture Lock & Plan [COMPLETE — Pending Final Checkpoint]

- **Outcome:** Empirically verified $0 financial/macro API stack, Windows-safe SQLite WAL+FTS5 store, locked FastAPI + Vite/React 19/Tailwind v4/Recharts v3 stack, refined system-of-record docs, and executable Milestone 1 vertical-slice plan.
- **Verification:** Live provider verification logged in `DECISIONS.md` (ADR-005..008); all core docs (`ARCHITECTURE.md`, `ROADMAP.md`, `GAP_ANALYSIS.md`, `TEST_PLAN.md`) present and synchronized.

## Milestone 1 — Deterministic Vertical Slice & Research Workstation UI [NEXT]

- **Outcome:** Enter any supported U.S. ticker (or deterministic offline fixture ticker) -> ingest & cache SEC EDGAR filings/XBRL fundamentals, Tiingo EOD prices, Finnhub news/quote, and FRED macro series in SQLite WAL+FTS5 -> compute deterministic quality metrics, Reverse-DCF implied growth & sensitivity matrix, `12m/3y/5y` scenarios, and non-overridable Hard Risk Gate (`CLEAR` / `CAUTION` / `VETO`) -> explore the Nordic Editorial Quant Desk web workstation (light & dark modes, live Reverse-DCF sliders, Recharts v3 charts, Evidence Drawer with FTS5 excerpts, and immutable Thesis Checkpoint logging).
- **Verification:** Full backend pytest/ruff/pyright suite, provider-boundary import guard tests, frontend vitest/tsc/eslint/build, Storybook core state stories, Playwright responsive walkthrough (`390px`, `768px`, `1440px`), independent `ui-reviewer` critique-and-fix pass, and zero critical/serious `axe-core` violations.

## Milestone 2 — Qualitative LLM Specialists, Adversarial Bull/Bear Debate & Citation Verification

- **Outcome:** Activate Stage 3–4 of the Level 2 architecture via a thin provider-agnostic `LLMClient` (`anthropic` primary on `claude-opus-5-5` with adaptive thinking, strict structured outputs, prompt caching, and server-side refusal fallback; optional `openai` / `google-genai` adapters for heterogeneous Bull vs. Bear routing). Run 3 lean qualitative specialists (Fundamental/Footnote Analyst, Forensic Red-Flag Auditor, Industry/Moat Analyst) + independent Bull and Bear adversarial passes, followed by a deterministic numerical citation verifier that flags unverified figures explicitly in the `Bull vs. Bear & Forensics` tab and links every cited claim to the Evidence Drawer.
- **Verification:** Schema-validation tests, deterministic verifier tolerance tests (matching vs. hallucinated numbers), mocked cross-provider routing tests, live smoke run on a real U.S. ticker, and Playwright + `axe-core` verification of the populated `Bull vs. Bear & Forensics` UI.

## Milestone 3 — Hardening, Live Watchlist Polish & Operational Calibration Readiness

- **Outcome:** End-to-end live-API smoke verification across multiple real U.S. tickers (`MSFT`, `COST`, `AAPL`), rate-limit/429 graceful degradation drills, multi-run thesis diff comparison view, and quarterly KPI / catalyst probability status updates preparing the Brier-score audit trail.
- **Verification:** Live-mode integration verification (with TTL cache-hit proof), full `TEST_PLAN.md` release gate, and clean repository documentation audit.
