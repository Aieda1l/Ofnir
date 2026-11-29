# Ofnir — Research & Architecture Baseline

**Status:** Initial baseline (pre-code). The harness should critique, validate, research further, and refine these choices before locking `docs/ARCHITECTURE.md` and Milestone 1 execution plans.

## 1. Product Vision

**Ofnir** is a personal AI equity research and investment intelligence system focused on medium-term (3–12 months) and long-term (1–10 years) investing. Its objective is to maximize risk-adjusted returns, identify mispriced opportunities, preserve capital, and produce auditable, evidence-backed research—not to act as an ungrounded stock-picking chatbot.

**Regulatory boundary:** Personal research and personal portfolio use only. Do not build multi-tenant paid advisory features unless explicitly scoped later with RIA compliance architecture.

## 2. Hardened 6-Stage Target Architecture (Level 2)

Prior critique of a naive 12+ LLM-persona design identified five structural flaws: simulated diversity (correlated blind spots across same-model personas), LLM arithmetic drift, zero edge from consensus public data alone, statistically broken multi-year return retraining, and linear scorecards masking fatal non-linear risks.

The baseline redesign compresses this into six disciplined stages:

1. **Point-in-Time Data & Adapter Layer (Hybrid / Data Engineering):**
   - Strictly decouple external financial feeds behind internal provider interfaces (`PriceProvider`, `FundamentalsProvider`, `FilingsProvider`, `MacroProvider`).
   - Store append-only local snapshots (e.g., DuckDB / PostgreSQL / Parquet) stamped with `source`, `retrieved_at`, and `as_of_date`.
   - Downstream modules never import vendor SDKs directly, allowing $0 placeholder feeds to swap to paid feeds later with zero engine rewrites.

2. **Deterministic Quant & Valuation Engine (Pure Code):**
   - All financial math runs deterministically in Python: ratios, ROIC, cash conversion, reverse-DCF sensitivity grids, Monte Carlo tails, local technical indicators, and portfolio correlation/covariance math.
   - Zero LLM arithmetic.

3. **Lean Qualitative Research Specialists (LLM):**
   - Replace 12+ overlapping personas with 3–4 tightly scoped qualitative roles (Fundamental/Footnote Analyst, Forensic Red-Flag Auditor, Industry/Moat Analyst) reading cached primary filings and news.
   - Every qualitative claim must cite a local cache record ID and filing/source timestamp.

4. **Adversarial Bull / Bear Debate & Verification (LLM + Code):**
   - Independent Bull and Bear passes (configurable across heterogeneous model providers to reduce correlated blind spots) generating falsifiable claims.
   - Independent verification layer checks numerical claims against the deterministic engine and source cache.

5. **Hard Risk Gate & Portfolio Context (Deterministic):**
   - Non-overridable vetoes for credible forensic red flags, severe liquidity distress, or existential solvency risk (high linear scores cannot average away fatal flaws).
   - Multi-horizon probabilistic scenarios (3m / 6m / 12m / 3y / 5y / 10y) paired with portfolio-aware context (position sizing, concentration, cash/index opportunity cost).

6. **Operational KPI & Calibration Audit Loop (Hybrid):**
   - Instead of overfitting weights to slow 3–10 year stock returns, log every thesis permanently and track quarterly operational KPIs (margins, retention, capex discipline, guidance) plus Brier scores on 6–12 month catalyst probabilities.

## 3. $0/Month Placeholder Data Stack (Starting Point)

Verify current free-tier limits and terms during Milestone 0 research before committing:

| Category | Candidate Free Source | Baseline Role |
| :--- | :--- | :--- |
| SEC Filings, XBRL, Form 4, 13F | SEC EDGAR (`edgartools`) | Permanent U.S. core |
| Macroeconomics & Point-in-Time Vintages | FRED & ALFRED | Permanent macro core |
| Normalized Financials | Financial Modeling Prep (Free tier) | Placeholder (rate-limited, ~5yr history) |
| Daily Price History | Stooq / Tiingo free / `yfinance` (fallback) | Placeholder (watch fragility & rate limits) |
| Quotes & Company News | Finnhub (Free tier) | Placeholder (historical candles paid) |
| Unified Wrapper Option | OpenBB Open Data Platform | Optional candidate to evaluate vs. lightweight custom adapters |

## 4. Known Failure Modes to Guard Against

- **Survivorship bias:** Free price feeds omit delisted/bankrupt tickers. Do not trust historical backtest performance metrics until survivorship-free history is loaded; prefer forward paper-tracking and point-in-time single-company analysis during MVP.
- **Look-ahead bias:** Restated financials overwrite originally filed numbers. Preserve raw SEC EDGAR filing timestamps.
- **Quota exhaustion:** Aggressive local caching is mandatory for a 20–100 stock personal watchlist.
- **Missing transcripts & consensus estimates:** Free tiers rarely include clean earnings transcripts or sell-side revisions; design optional ingestion slots (including manual upload/paste) rather than blocking MVP.

## 5. Open Questions for Harness Research & Brainstorming

1. **Stack choice:** Optimal backend/frontend pairing for a single-user local-first web app (e.g., FastAPI + DuckDB/SQLite + Next.js/Vite React with Tailwind & `shadcn/ui`).
2. **Provider verification:** Confirm live free-tier quotas, terms of service, and reliability of SEC EDGAR (`edgartools`), FRED/ALFRED, FMP, Finnhub, Tiingo, and Stooq right now, and whether OpenBB helps or violates the Simplicity Gate.
3. **MVP vertical slice:** Confirm the single smallest end-to-end user journey that delivers immediate value while testing all six architectural boundaries.
4. **LLM orchestration:** Best provider-agnostic SDK/abstraction for structured outputs, citation verification, and optional multi-provider Bull/Bear routing without premature framework bloat.
5. **UX paradigm:** Information density, financial typography (tabular numerals), chart clarity, citation drill-down drawers, and thesis-diff views for a desktop-first (yet responsive) research workstation.
