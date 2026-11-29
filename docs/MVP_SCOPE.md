# Ofnir — MVP Scope & Acceptance Criteria

**Status:** Locked (Milestone 0 verified, 2026-11-29; delivered across Milestone 1 deterministic/UI slice and Milestone 2 LLM specialist/verification slice)

## 1. MVP Objective

Deliver one complete, end-to-end **single-ticker equity research vertical slice** on a **$0/month placeholder data stack** that proves all six layers of the hardened Level 2 architecture:

> Enter a U.S. stock ticker -> ingest & locally cache timestamped SEC EDGAR filings, FRED macro context, and free price/fundamental history -> compute deterministic financial quality, reverse-DCF expectations, and hard forensic/liquidity risk gates -> run lean qualitative agents plus adversarial Bull/Bear debate with citation verification -> review an interactive Investment Dossier UI -> save a permanent Thesis Checkpoint with falsifiable operational KPIs and catalyst probabilities.

## 2. In Scope (MVP)

| Area | Included in MVP |
| :--- | :--- |
| **Data Ingestion & Cache** | Provider Adapter Layer (`PriceProvider`, `FundamentalsProvider`, `FilingsProvider`, `NewsProvider`, `MacroProvider`) backed by a single local **SQLite (WAL + FTS5 + JSON1)** store. Locked $0 adapters: SEC EDGAR (`edgartools` + `data.sec.gov` XBRL `companyfacts` for both filings and primary fundamentals), Tiingo Free EOD REST (`PriceProvider`), Finnhub Free (`NewsProvider` + spot quotes only; never paid candles), and FRED/ALFRED (`MacroProvider`) with client-side rate limiting and append-only `source` / `retrieved_at` / `as_of_date` metadata. FMP Free (87-symbol cap) and Stooq (2026 CAPTCHA gate) are explicitly excluded. |
| **Deterministic Quant Engine** | Pure Python calculation of core financial metrics (revenue/FCF growth, ROIC, operating & FCF margins, leverage/interest coverage, dilution/SBC), local price trend context, **Reverse-DCF** (market-implied growth rate + sensitivity grid), and probability-weighted multi-horizon scenario math (`12m`, `3y`, `5y`) where all numbers are computed deterministically from explicit assumptions. |
| **Hard Risk Gate** | Non-overridable deterministic rules + forensic flag checks (e.g., going-concern language, severe liquidity/coverage distress, extreme cash-flow-to-net-income divergence, severe share dilution) that force a `VETO` or `CAUTION` banner regardless of upside narrative. |
| **Lean Qualitative Agents** | 3 scoped LLM specialists (Fundamental/Footnote Analyst, Forensic Red-Flag Auditor, Industry/Moat Analyst) + independent **Bull-Case** and **Bear-Case** adversarial passes (configurable across distinct model providers when multiple keys are present). Structured JSON outputs with mandatory `cache_record_id` citations. |
| **Verification Pass** | Deterministic checker validating that numerical figures cited in LLM narratives match cached filings or quant engine outputs within defined tolerance, flagging unverified claims explicitly in the UI. |
| **Thesis & KPI Log** | Persistent local record of saved theses: valuation snapshot, conviction/action (`Buy`, `Watch`, `Pass / Cash`, `Avoid`), 3–5 falsifiable quarterly operational KPIs, explicit thesis-invalidation triggers, and 6–12 month catalyst probability predictions ready for future Brier-score grading. |
| **Workstation UI (Vertical Slice)** | Responsive web app built per the 7-stage UI Development Workflow: Ticker Command/Watchlist Entry, Interactive Stock Dossier (Header + Hard Risk Gate banner, Deterministic Valuation & Reverse-DCF interactive sensitivity view, Citation-Backed Qualitative & Adversarial Bull/Bear panels, Source Citation Inspector drawer), and Thesis Checkpoint composer/history view—with complete loading, empty, error, and success states. |

## 3. Out of Scope (Deferred to `docs/BACKLOG.md`)

- Full-universe market screening across thousands of tickers (free API quotas forbid it).
- Historical portfolio backtesting (explicitly blocked until survivorship-free delisted ticker data is integrated).
- Paid institutional feeds (FactSet, Capital IQ, Bloomberg, paid FMP/Polygon tiers).
- Live brokerage account syncing, automated rebalancing, and tax-lot harvesting.
- Multi-user authentication, cloud deployment, or external client advisory features.
- Automatic live earnings call transcript scraping (optional manual transcript paste/upload may be added post-MVP or if trivially supported without scope creep).
- Automated weight self-tuning / reinforcement learning on historical returns.

## 4. Measurable MVP Acceptance Criteria

1. **Zero-Cost End-to-End Ingestion:** Given a valid U.S. ticker (e.g., `MSFT`, `COST`, `AAPL`), Ofnir fetches and caches primary SEC EDGAR filings, FRED macro series, and EOD price history using only $0 public/free APIs; re-running the same ticker within the cache TTL makes zero redundant external API calls.
2. **Provider Swappability Proof:** Zero downstream modules (quant engine, risk gates, agents, UI API routes) import external provider SDKs directly; a unit test suite validates every provider contract against mocked adapters.
3. **Deterministic Math Integrity:** 100% of displayed ratios, reverse-DCF outputs, scenario expected returns, and risk gate statuses are produced by deterministic Python code covered by unit tests—zero valuation arithmetic is delegated to an LLM.
4. **Hard Risk Veto Enforcement:** Automated tests confirm that triggering a hard risk veto (e.g., simulated liquidity/solvency distress or forensic going-concern flag) overrides positive valuation scores and surfaces an unmissable `VETO` state in both API payload and UI.
5. **Grounded & Verified AI Output:** Every Bull, Bear, and specialist finding conforms to strict schema validation, links to a real `cache_record_id` inspectable in the UI citation drawer, and marks any unverified numerical claim clearly.
6. **Permanent Thesis Persistence:** User can save a thesis checkpoint with operational KPIs and catalyst probabilities, reload the app, and inspect the immutable historical snapshot alongside any newer runs.
7. **UI Quality & Verification Gates:** The vertical slice passes all 7 stages of the UI Development Workflow: documented `DESIGN_BRIEF.md`, responsive Playwright inspection (mobile `390x844`, tablet `768x1024`, desktop `1440x900`) with screenshot review, independent `ui-reviewer` critique-and-fix pass, zero `axe-core` critical/serious accessibility violations, zero console/network errors on the happy path, and green lint/typecheck/test/build checks.
8. **Deterministic Offline Verification Mode:** The full end-to-end vertical slice (ingestion cache, quant math, Reverse-DCF, Hard Risk Gate veto/caution/clear paths, citation provenance drawer, thesis persistence, and Playwright E2E suite) runs reproducibly against realistic local fixture snapshots with zero external network calls or paid API keys required.
