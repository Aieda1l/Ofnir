# Ofnir — Outcome-Level Roadmap

**Status:** Complete (Phases A-E Verified 2026-12-04; per ADR-009 through ADR-012)

Ordered, independently verifiable phases building an evidence-driven, risk-aware AI equity research and investment intelligence platform at $0/month financial data cost. Satisfies and extends all MVP acceptance criteria (`docs/MVP_SCOPE.md`).

## Milestone 0 — Research Verification, Architecture Lock & Plan [COMPLETE]

- **Outcome:** Empirically verified $0 financial/macro API stack, Windows-safe SQLite WAL+FTS5 store, locked FastAPI + Vite/React 19/Tailwind v4/Recharts v3 stack, and baseline docs.
- **Verification:** Logged in `DECISIONS.md` (ADR-001..008); initial storage and provider vertical slice passing 20 tests.

## Phase A — Financial Data Correctness, Multi-Form SEC & Free Data Ecosystem [COMPLETE]

- **Outcome:** Eliminate all six confirmed data-integrity defects: atomic SQLite transactions + versioned migrations + point-in-time `as_of_date` queries; multi-form SEC EDGAR catalog (`10-K`, `10-Q`, `8-K`, amendments, `Form 4`, `DEF 14A`, `SC 13D/13G`, `20-F`/`6-K`) via `submissions/CIK.json` + `edgartools`; XBRL cumulative-to-standalone quarterly reconstruction (`Q1`/`Q2`/`Q3`/`Q4`), 52/53-week fiscal alignment, canonical financial concepts, and accounting reconciliation checks; corporate-action-aware Tiingo price sync with split/dividend drift detection; multi-year FRED/ALFRED macro regime series; HTTP retry/backoff; graceful per-provider degradation without fabricated zeros; and multi-company realistic offline fixtures.
- **Verification:** Comprehensive unit, integration, point-in-time leakage, corporate-action drift, XBRL YTD/Q4 reconstruction, and provider-failure tests (`pytest`, `ruff`, `pyright`).

## Phase B — Deterministic Investment Intelligence & Opportunity Discovery [COMPLETE]

- **Outcome:** Pure-Python deterministic engines with zero vendor/LLM leakage:
  1. **Accounting Quality & Fundamental Engine:** TTM & multi-year ROIC, incremental ROIC, gross profitability, cash conversion, Sloan accruals, Piotroski F-Score, Beneish M-Score, Altman Z-Score, dilution/SBC economics, and price momentum (`12-1m`, `6m`, volatility, max drawdown).
  2. **Comprehensive Sector-Aware Valuation Engine:** Forward DCF, Reverse-DCF bisection solver + 5x5 sensitivity grid, scenario-based `12m/3y/5y` returns, peer/historical multiples, residual-income (financials/REITs), and probabilistic Monte Carlo return distributions with explicit uncertainty bounds.
  3. **Evidence-Backed Signal & Broad-Universe Discovery Engine:** Universe ingestion, liquidity & eligibility filters, sector-relative peer ranking, separate provisional medium-term (3–12m) and long-term (1–10y) multifactor opportunity scores, value-trap & deterioration detectors, and deterministic research prioritization.
  4. **Context-Aware Hard Risk Gate:** Non-overridable `CLEAR` / `CAUTION` / `VETO` / `INSUFFICIENT_DATA` rules adapted by business model (operating company vs. bank/financial/REIT/high-growth) plus FTS5 filing red-flag scans.
- **Verification:** Golden-reference accounting tests, property-based financial invariant tests, sector-model tests, and deterministic offline multi-ticker discovery & risk gate verification.

## Phase C — Portfolio Intelligence, Thesis Monitoring & Validation Laboratory [COMPLETE]

- **Outcome:**
  1. **Portfolio Intelligence Engine:** Holdings tracking, position/sector concentration limits, correlation & Ledoit-Wolf/constant-correlation covariance shrinkage, beta, drawdown/stress tests, expected shortfall, risk-based & equal-weight sizing, cash/risk-free & passive benchmark opportunity cost, and disciplined `Buy`/`Hold`/`Watch`/`Reduce`/`Exit`/`No-Action` decision support.
  2. **Versioned Falsifiable Thesis & Monitoring Engine:** Immutable versioned theses with falsifiable KPIs, invalidation triggers, catalyst probabilities, material-event impact evaluation, and retrospective-rewrite prevention.
  3. **Point-in-Time Validation Laboratory:** Walk-forward historical evaluation (with explicit survivorship-bias guardrails), prospective paper portfolios, strategy benchmark comparison (passive index, equal-weight, simple value+quality, QVM multifactor, QVM+risk gate, full Ofnir), transaction cost/slippage modeling, Sharpe/Sortino/IR/drawdown/turnover/Brier calibration metrics, and versioned experiment ledger.
- **Verification:** Look-ahead leakage tests, paper-portfolio accounting & transaction-cost invariant tests, Brier-score calibration tests, and reproducible strategy-comparison runs.

## Phase D — Grounded AI Research Intelligence & Evidence Verification [COMPLETE]

- **Outcome:** Thin provider-agnostic `LLMClient` protocol (`anthropic` primary + optional `openai`/`google-genai`/local OpenAI-compatible adapters) with prompt-injection sanitization treating all external documents strictly as untrusted data. 3 lean qualitative specialists (Fundamental/Footnote, Forensic Auditor, Industry/Moat) + blind independent Bull/Bear adversarial passes producing structured claims (`reported_fact`, `calculated_fact`, `interpretation`, `forecast`, `assumption`, `contradiction`) with mandatory `cache_record_id` citations, verified by a deterministic numerical & claim consistency checker.
- **Verification:** Schema validation, prompt-injection tests, deterministic verifier tolerance tests (matching vs. fabricated figures), cross-provider routing tests, and offline/mocked end-to-end research pipeline tests.

## Phase E — FastAPI Backend API & Nordic Editorial Quant Desk Workstation UI [COMPLETE]

- **Outcome:** Complete FastAPI REST + native SSE API covering discovery rankings, single-ticker dossiers, live Reverse-DCF recalculation, evidence inspection, thesis management, portfolio intelligence, and validation lab results; plus responsive Vite + React 19 + TypeScript + Tailwind v4 + Recharts v3 workstation built per the 7-stage UI Development Workflow.
- **Verification:** Full backend (`pytest`, `ruff`, `pyright`) and frontend (`tsc`, `eslint`, `vitest`, `build`, `build-storybook`, Playwright responsive `390px`/`768px`/`1440px` light/dark, independent UI critique, zero critical/serious `axe-core` violations).
