# Ofnir — Product Brief

**Status:** Locked (Milestone 0 verified, 2026-11-29)

## 1. Primary User

A single, analytically minded individual investor managing a concentrated personal U.S. equity watchlist (20–100 companies) and portfolio over **medium-term (3–12 months)** and **long-term (1–10 years)** horizons. The user wants institutional-caliber research discipline, transparent financial math, and permanent thesis accountability without paying $150,000+/year for enterprise data terminals or babysitting ungrounded chat prompts.

## 2. Core Problem

Retail investors using general-purpose AI chatbots for equity research face five structural failures:

1. **Hallucinated or stale financial numbers** because models rely on training memory or unverified web snippets rather than timestamped SEC filings.
2. **LLM arithmetic drift** when models attempt valuation, ratio calculations, or sensitivity math in prose.
3. **Sycophantic confirmation bias** where a single prompt produces a polished narrative that agrees with the user's framing instead of stress-testing falsifiable bear cases.
4. **Averaged-away fatal flaws** when linear scorecards allow strong growth narratives to mask accounting red flags, severe dilution, or liquidity distress.
5. **No institutional memory**—theses, assumptions, and catalyst probabilities vanish into chat history, preventing honest post-mortems or calibration tracking.

## 3. Desired Product Outcome

Ofnir acts as a **local-first personal equity research workstation** that converts raw primary filings, macro data, and market prices into auditable investment dossiers and tracked theses:

- **Every number is deterministic and traceable** to a locally cached, timestamped primary record (`source`, `retrieved_at`, `as_of_date`).
- **Every qualitative claim is grounded** in specific filing sections or disclosures and subjected to adversarial Bull vs. Bear scrutiny.
- **Hard risk gates override optimism** when forensic or solvency red flags trip defined thresholds.
- **Every decision becomes a logged experiment** tracked against quarterly operational KPIs (margins, cash conversion, capital allocation, guidance) and catalyst probability calibration (Brier scores)—not noisy short-term price noise.
- **Recommending cash, an index benchmark, or "no action"** is treated as a first-class, respected outcome when risk-adjusted upside is insufficient.

## 4. Core Product Principles

1. **Deterministic math, qualitative LLM reasoning:** Python computes every ratio, reverse-DCF implied growth rate, scenario weighting, and risk metric; LLMs interpret footnotes, moats, governance, and adversarial counterarguments.
2. **Zero-lock-in, point-in-time data architecture:** Start on $0/month authoritative public and free-tier feeds (SEC EDGAR filings + XBRL `companyfacts` preserving original `filed` dates, FRED/ALFRED vintages, Tiingo EOD prices, and Finnhub news/spot quotes) behind strict provider adapters so paid feeds can drop in later without rewriting analysis engines or silently overwriting restated history.
3. **Honest epistemic boundaries:** Never display survivorship-biased historical backtests as validated alpha; clearly badge placeholder data limitations, missing transcripts, and model assumptions.
4. **Evidence before conviction:** Surface primary filing citations, sensitivity ranges, and falsification triggers prominently—never hide uncertainty behind a single fake-precision price target.

## 5. Constraints

- **Budget:** $0/month data cost during MVP (using official public APIs and free tiers); modest pay-as-you-go LLM API usage.
- **Runtime:** Single-user, local-first web application runnable on a personal workstation without managed cloud orchestration.
- **Coverage (MVP):** U.S.-listed public equities covered by SEC EDGAR.
- **Compliance:** Strictly personal research and decision support—not automated brokerage execution and not commercialized investment advice.

## 6. Explicit Non-Goals

- **Day trading, intraday technical bots, or high-frequency signals.**
- **Automated order routing or live brokerage execution.**
- **Multi-tenant SaaS, user billing, or commercial RIA advisory workflows.**
- **Survivorship-biased historical strategy backtesting on free feeds.**
- **Sprawling 12+ overlapping AI analyst personas running on identical prompts.**
