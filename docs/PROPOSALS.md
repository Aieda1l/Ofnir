# Ofnir Capability Expansion Proposals

**Status:** Pending approval  
**Prepared:** 2026-12-04  
**Scope:** Personal, local-first U.S. equity research using free or public data sources

This document records proposed post-MVP capability improvements for review. Each proposal remains pending until explicitly approved. The current MVP boundary and accepted architecture decisions remain in force until approval is recorded.

## Executive Assessment

Ofnir already has a strong foundation for an individual investment research workstation. The roadmap records Phases A–D as complete and Phase E, the API and workstation UI, as in progress. The implemented platform includes point-in-time SEC/XBRL normalization, deterministic accounting and valuation engines, broad-universe discovery, portfolio risk analysis, thesis monitoring, a validation laboratory, specialist LLM analysis, adversarial Bull/Bear review, and deterministic claim verification.

The largest remaining opportunity is source coverage and live ingestion completeness. Adding more LLM personas is unlikely to improve the platform as much as completing SEC ownership ingestion, expanding macro and earnings evidence, and making market-data coverage limits visible. Free sources can support rigorous research workflows, but they cannot provide complete institutional data coverage.

## Verified Current-State Findings

| Area | Current implementation evidence | Consequence |
|---|---|---|
| SEC filing catalog | `sec_edgar.py` catalogs Forms 4, 13F-HR, 10-K/Q, 8-K, proxy, activist, and foreign-issuer filings. | Catalog presence does not mean each form is fully parsed. |
| Insider transactions | `parse_form4_xml()` exists, but live `fetch_filings()` initializes `insider_txns` as an empty list and returns it without fetching or parsing Form 4 documents. | Live insider signals can remain empty even though downstream quant and discovery code supports them. |
| Institutional ownership | 13F-HR and 13F-HR/A appear in the filing catalog. No 13F holdings parser or normalized institutional-position ingestion path was found in `backend/ofnir/`. | Institutional ownership changes are not currently available as parsed portfolio data. |
| Filing text depth | Live text extraction requests one 10-K, one 10-Q, and two 8-K filings. | The broader filing catalog has more coverage than the indexed full-text research corpus. |
| Macro data | FRED defaults to six series — DGS10, DGS2, FEDFUNDS, CPIAUCSL, BAMLH0A0HYM2, and UNRATE — with a five-year observation lookback. ALFRED real-time metadata is supported. | The macro foundation is useful but narrow for regime, sector, commodity, housing, and liquidity research. |
| Price history | Tiingo's initial fetch defaults to five years. The service incrementally fetches newer dates and can perform a full resync. | The 30+ year history claim in older architecture/decision text is not the current adapter default and should be verified against the active free-tier terms. |
| News | Finnhub fetches up to 20 company-news items from the prior 30 days and supports spot quotes. Its paid candle endpoint is explicitly disallowed. | News context is recent and narrow, with no free historical candle feed through this adapter. |

Primary code references include `backend/ofnir/providers/sec_edgar.py` (catalog, Form 4 parser, and live fetch path), `backend/ofnir/providers/fred.py`, `backend/ofnir/providers/tiingo.py`, and `backend/ofnir/providers/finnhub.py`.

## Proposed Enhancements

### P-01 — Complete Live SEC Form 4 Ingestion

**Priority:** P0  
**Status:** Pending approval

Wire the existing Form 4 parser into the live SEC ingestion path. Retrieve filings by accession, parse transaction details, preserve filing and transaction dates, attach source provenance, and persist transactions through the existing storage repository. Handle amendments and duplicate submissions idempotently. Extend parsing to derivative transactions where they materially affect interpretation.

**Acceptance criteria**

- Live and fixture ingestion populate the same normalized insider-transaction model.
- Form 4 and amendment records retain accession, filed date, transaction date, insider role, transaction code, shares, price, and provenance.
- Open-market purchases and sales are distinguished from grants, gifts, exercises, and other transaction types before producing signals.
- Point-in-time queries exclude transactions filed after the requested research date.
- Tests cover amendments, duplicate ingestion, missing XML, and common transaction-code edge cases.

### P-02 — SEC 13F Institutional Holdings and Change Analysis

**Priority:** P0  
**Status:** Pending approval

Parse 13F-HR and 13F-HR/A information tables into manager-level holdings snapshots. Preserve the reporting manager, report period, filing date, issuer identifiers, reported value, share count, security type, and put/call classification when supplied. Calculate new positions, exits, increases, reductions, and concentration changes between reported quarters.

**Acceptance criteria**

- Holdings are queryable by manager and reporting quarter with filing provenance.
- Amendment handling prevents double-counting superseded reports.
- Change analysis compares compatible issuer/security identifiers and reports unmatched mappings explicitly.
- UI and agent output clearly display the report period and filing date.
- Documentation explains the statutory reporting delay and that 13F data does not reveal short positions or real-time holdings.

### P-03 — Broaden Macroeconomic and Policy Intelligence

**Priority:** P1  
**Status:** Pending approval

Expand the curated macro series set to cover real yields, inflation expectations, credit conditions, employment, housing, industrial activity, growth, dollar strength, and relevant commodity prices. Prefer FRED/ALFRED series where they provide sufficient coverage. Add direct BLS, BEA, Treasury Fiscal Data, EIA, or CFTC integrations only where they provide a clear improvement in source authority, freshness, or fields unavailable through the existing adapter.

**Acceptance criteria**

- Every series has a documented definition, unit, frequency, source, update cadence, and known revision behavior.
- Historical research uses ALFRED vintages or equivalent point-in-time releases where available.
- Missing or stale series are surfaced as unavailable or degraded, never silently replaced with zero.
- Macro regime outputs cite the underlying observations and their vintage dates.

### P-04 — Earnings, Guidance, and Catalyst Evidence

**Priority:** P1  
**Status:** Pending approval

Improve extraction of earnings-related 8-K items and exhibits, including results, guidance, material changes, and management commentary. Promote the existing backlog item for manual ingestion of earnings transcripts, shareholder letters, and investor presentations. Keep user-supplied documents in the same provenance and prompt-injection-sanitization pipeline as fetched filings.

**Acceptance criteria**

- Earnings releases and relevant 8-K exhibits are indexed with filing accession and publication date.
- Extracted guidance and operating metrics link to source excerpts and retain reported units and periods.
- Manual documents record their source, upload time, publication date when known, and content hash.
- Agents distinguish reported results, management guidance, analyst interpretation, and model assumptions.

### P-05 — Historical Market Coverage and Market Regime Context

**Priority:** P1  
**Status:** Pending approval

Verify Tiingo's current free-tier historical availability and terms, then expose a configurable initial backfill window within those limits. Resolve the discrepancy between the five-year implementation default and older 30+ year architecture claims. Extend market context for the tracked universe using available daily data, including benchmark-relative strength, sector/industry rotation, volatility, drawdown, and breadth where coverage is adequate.

**Acceptance criteria**

- Actual available history, missing sessions, corporate-action adjustment status, and source freshness are visible per instrument.
- Backfill respects provider quotas and records the requested and delivered date ranges.
- Breadth and rotation statistics disclose universe coverage and avoid implying full-market coverage when only a watchlist or proxy set is available.
- Historical validation remains blocked from claiming survivorship-free results until delisted-security coverage is demonstrated.

### P-06 — Optional Options and International Data

**Priority:** P2  
**Status:** Pending approval

Evaluate free and public sources for options/volatility context and non-U.S. equities. Treat each as an optional enrichment with explicit coverage, licensing, delay, and reliability metadata. Do not make incomplete free chains or international coverage a dependency for core valuation or risk decisions.

**Acceptance criteria**

- Each candidate source passes a documented availability, terms, quota, and reliability review before implementation.
- Missing or delayed observations are clearly represented.
- International accounting and market data retain market-specific calendars, currencies, filing conventions, and point-in-time dates.

## Cross-Cutting Data Quality Requirements

Apply these requirements to every approved source expansion.

- Preserve immutable source identifiers, retrieval timestamps, publication/filing dates, effective dates, and point-in-time vintage metadata.
- Expose per-source freshness, lookback depth, coverage, missingness, and degradation state in the workstation.
- Keep calculations deterministic and ensure every qualitative claim links to inspectable evidence.
- Test stale-cache fallback, rate limiting, retries, partial failures, amendment handling, and point-in-time cutoff behavior.
- Never describe FINRA daily short-sale volume as outstanding short interest. Treat borrow availability and true short-interest history as separate data requirements.

## Known Free-Source Limits

Even after these proposals, free sources are unlikely to provide a complete substitute for consolidated real-time market feeds, comprehensive analyst estimate/revision histories, full options surfaces, securities-lending and borrow data, or a survivorship-free delisted-equity history. 13F reports are delayed snapshots and omit short positions. Earnings transcripts may require manual user-provided documents. Ofnir should expose these limitations in data-quality metadata and avoid implying coverage it does not possess.

## Approval Register

| ID | Proposal | Priority | Decision | Approver | Date |
|---|---|---:|---|---|---|
| P-01 | Complete live SEC Form 4 ingestion | P0 | Pending | — | — |
| P-02 | SEC 13F institutional holdings | P0 | Pending | — | — |
| P-03 | Broaden macroeconomic intelligence | P1 | Pending | — | — |
| P-04 | Earnings, guidance, and catalyst evidence | P1 | Pending | — | — |
| P-05 | Historical market coverage and regime context | P1 | Pending | — | — |
| P-06 | Optional options and international data | P2 | Pending | — | — |

These proposals are post-MVP candidates. Sequence approved work after the active Phase E API/UI verification gates unless the project owner explicitly reprioritizes the roadmap. Approval of an item should be recorded here before its scope is added to the active plan, roadmap, or implementation.

## Project Documentation Reconciliation

The live checkpoint and roadmap describe Phase E as active and Phases A–D as complete. `docs/GAP_ANALYSIS.md` still identifies itself as a 2026-11-29 Milestone 0 snapshot, and the active 2026-11-29 Milestone 1 plan retains unchecked task markers. Refresh those records against current code and verification evidence before using them for progress reporting or release decisions.
