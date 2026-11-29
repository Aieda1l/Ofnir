# Ofnir — Architectural Decision Log

Append-only record of material product, architecture, and engineering tradeoffs. Supersede earlier decisions with new entries rather than rewriting history.

---

## ADR-001: Hardened 6-Stage Hybrid Architecture Over 12+ LLM Personas

- **Date:** 2026-11-28
- **Status:** Accepted (Baseline)
- **Context:** An initial concept proposed 12+ specialized LLM personas (Fundamental, Quant, Macro, Forensic, Industry, Technical, Sentiment, Valuation, Risk, Catalyst, Contrarian, Portfolio Manager, Bull, Bear, CIO).
- **Decision:** Compress to a 6-stage hybrid system: (1) Point-in-Time Data & Adapter Layer, (2) Deterministic Python Quant & Valuation Engine, (3) 3–4 lean qualitative LLM specialists, (4) adversarial Bull/Bear debate with verification, (5) deterministic Hard Risk Gate & portfolio context, and (6) quarterly operational KPI + Brier-score audit log.
- **Rationale:** Running 12+ personas on the same model creates correlated blind spots ("simulated diversity"), compounds latency/cost, and introduces LLM arithmetic drift. Separating deterministic math from focused qualitative reasoning maximizes accuracy and auditability.

## ADR-002: Strict Provider Adapter Layer for $0 Placeholder Data

- **Date:** 2026-11-28
- **Status:** Accepted (Baseline)
- **Context:** Institutional financial feeds cost $30k–$100k+/year each, making them impractical for a solo personal build. Free APIs (SEC EDGAR, FRED/ALFRED, FMP Free, Finnhub Free, Stooq/Tiingo/`yfinance`) allow $0/month MVP development but carry rate limits, fragility, and survivorship bias.
- **Decision:** Isolate all external financial data providers behind internal Python interfaces and an append-only local snapshot cache stamped with `source`, `retrieved_at`, and `as_of_date`. Forbid downstream engines from importing vendor SDKs.
- **Rationale:** Enables immediate $0/month MVP delivery while guaranteeing that future upgrades to paid point-in-time feeds require swapping adapter modules only, with zero downstream rewrites.

## ADR-003: Personal-Use Regulatory Boundary & No Survivorship-Biased Backtests

- **Date:** 2026-11-28
- **Status:** Accepted (Baseline)
- **Context:** Free equity price feeds omit delisted/bankrupt tickers, and providing personalized investment advice to external users triggers SEC/state RIA obligations.
- **Decision:** Scope Ofnir strictly to single-user personal research and portfolio tracking. Block historical strategy backtesting metrics until survivorship-free delisted ticker history is loaded; focus MVP evaluation on point-in-time single-company analysis and forward operational KPI / Brier-score tracking.
- **Rationale:** Prevents misleading backtest overfitting and avoids regulatory/compliance scope creep.

## ADR-004: 7-Stage UI Delivery & Approved Component Ecosystem

- **Date:** 2026-11-28
- **Status:** Accepted (Baseline)
- **Context:** Financial dashboards quickly degrade into cluttered, inconsistent, inaccessible prototypes when built code-first without token discipline or browser verification.
- **Decision:** Require every UI milestone to execute the 7-stage UI Development Workflow defined in `AGENTS.md` (Design Brief -> Repo Audit -> Design System -> Vertical Slice -> Playwright Browser Inspection -> Critique-and-Fix Pass -> Automated Quality Gates including `axe-core`), using the approved UI ecosystem incrementally per the Simplicity Gate.
- **Rationale:** Guarantees accessible, visually coherent, verified interfaces with concrete browser evidence.

## ADR-005: Verified $0 Data Provider Stack & Rejection of OpenBB Platform

- **Date:** 2026-11-29
- **Status:** Accepted (Refines `RESEARCH_BASELINE.md` Section 3)
- **Context:** Live verification of 2025-2026 free-tier limits invalidated two baseline assumptions: (1) Financial Modeling Prep deprecated `/api/v3` (Aug 31, 2025) and restricted free `/stable/` statements and EOD prices to 87 selected US symbols; (2) Stooq added an on-site CAPTCHA/JS `apikey` requirement to `/q/d/l/` in 2026 and returns HTTP 200 on quota exhaustion. OpenBB V5 (Sept 2026) supports Python 3.13+ but removed `openbb-fmp` and `openbb-yfinance` while adding plugin/wrapper overhead.
- **Decision:** Lock five strict internal Python `Protocol` interfaces behind `backend/ofnir/providers/`: (1) `FilingsProvider` -> SEC EDGAR (`edgartools >= 6.0` + `data.sec.gov`, throttled `<= 8 req/sec`); (2) `FundamentalsProvider` -> SEC EDGAR XBRL `companyfacts` with deterministic normalizer preserving `accn` and `filed` dates; (3) `PriceProvider` -> Tiingo Free EOD REST (50 req/hr, 1,000 req/day, 500 symbols/mo, 30+ yrs OHLCV, incremental delta fetches); (4) `NewsProvider` -> Finnhub Free (`/company-news` + `/quote` only; never paid `/stock/candle`); (5) `MacroProvider` -> FRED & ALFRED REST (`<= 100 req/min`, native `realtime_start`/`realtime_end` vintages). Reject OpenBB Platform under the Simplicity Gate.
- **Rationale:** Covers 100% of SEC-reporting US equities at $0/mo with authentic point-in-time `filed`-date provenance, clean official REST APIs, zero vendor SDK leakage downstream, and minimal dependencies.

## ADR-006: SQLite (WAL + FTS5 + JSON1) Over DuckDB for Local Append-Only Store

- **Date:** 2026-11-29
- **Status:** Accepted
- **Context:** Ofnir runs on Windows 11 with a FastAPI backend serving concurrent UI reads, SSE streaming writes, and full-text excerpt lookups across cached SEC filings. DuckDB uses strict OS-level `LockFileEx` locking on Windows (blocking concurrent processes even in `read_only=True` mode while a writer handle is open) and its `fts` index is static/rebuild-only.
- **Decision:** Use a single local SQLite database configured with `PRAGMA journal_mode=WAL;`, `PRAGMA busy_timeout=5000;`, `PRAGMA synchronous=NORMAL;`, `PRAGMA foreign_keys=ON;`, bundled `FTS5` (real-time BM25 + `snippet()` over `filing_chunks`), and `JSON1` for append-only `cache_records`, normalized `financial_facts`, `price_bars`, `macro_series`, and immutable `thesis_checkpoints`.
- **Rationale:** Zero external services, rock-solid Windows concurrency under FastAPI, native incremental full-text search for the Evidence Drawer, and trivial single-file local backup. DuckDB/Parquet can be revisited later only if multi-thousand-ticker OLAP screening enters scope.

## ADR-007: FastAPI Native SSE + Vite/React 19/Tailwind v4/Recharts v3 Workstation Stack

- **Date:** 2026-11-29
- **Status:** Accepted
- **Context:** Ofnir is a single-user, local-first web workstation paired with a Python 3.13 financial/quant backend. It needs low-latency interactive sensitivity recalculation, staged pipeline progress streaming, accessible financial visualizations, and lean maintenance.
- **Decision:** Use FastAPI (`>=0.135.0`) on Python 3.13 (`uv`) with native `fastapi.sse.EventSourceResponse` / `ServerSentEvent` (zero extra SSE package) for backend APIs and staged pipeline streaming. Use Vite + React 19 + TypeScript (`pnpm 10`) with Tailwind CSS v4 (`@tailwindcss/vite`, CSS-first `@theme` tokens), `shadcn/ui` + Radix UI, `lucide-react`, Recharts v3 (typed natively for v3 tooltip/legend props), `cmdk >= 1.1.0`, `sonner >= 2.0.0`, and `motion >= 12.0.0`. Verify with Playwright + `@axe-core/playwright` + Storybook (`@storybook/react-vite`). Reject Next.js SSR overhead under the Simplicity Gate.
- **Rationale:** Minimizes moving parts (one Python API process, one static/Vite SPA), gives first-class React 19 compatibility across all UI dependencies, and matches every requirement in `DESIGN_BRIEF.md`.

## ADR-008: Thin Internal `LLMClient` Adapter Over Official SDKs (Milestone 2)

- **Date:** 2026-11-29
- **Status:** Accepted
- **Context:** Stages 3–4 require structured JSON outputs, filing prompt caching, citation verification, and optional heterogeneous cross-provider routing for Bull vs. Bear passes—without leaking vendor SDKs into domain engines or pulling in heavy proxy frameworks.
- **Decision:** Define a thin internal `LLMClient` protocol in `backend/ofnir/llm/` backed by official SDKs (`anthropic` primary using `claude-opus-5-5`, adaptive thinking `thinking={"type": "adaptive"}`, structured outputs via `output_config.format`, prompt caching, and server-side refusal fallbacks; optional `openai` and `google-genai` adapters for heterogeneous Bull/Bear routing). Defer `litellm` and heavyweight agent frameworks under the Simplicity Gate. Implement deterministic data/quant/risk/UI/thesis in Milestone 1 and wire `LLMClient` + specialists + adversarial verification in Milestone 2.
- **Rationale:** Zero-day access to native structured outputs and prompt caching, minimal dependency footprint on Python 3.13, strict provider isolation, and clean vertical-slice milestone sequencing.
