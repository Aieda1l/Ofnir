"""Deterministic offline fixture providers for zero-key end-to-end verification."""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

from ofnir.providers.fred import DEFAULT_MACRO_SERIES
from ofnir.providers.protocols import (
    FilingsFetchResult,
    FundamentalsFetchResult,
    MacroFetchResult,
    NewsFetchResult,
    NewsItem,
    PricesFetchResult,
    QuoteFetchResult,
    QuoteSnapshot,
)
from ofnir.storage.models import (
    FilingChunk,
    FinancialFact,
    MacroObservation,
    PriceBar,
)

SUPPORTED_FIXTURE_TICKERS = {"MSFT", "VETO"}


def _require_supported_ticker(ticker: str) -> str:
    normalized = ticker.strip().upper()
    if normalized not in SUPPORTED_FIXTURE_TICKERS:
        supported = ", ".join(sorted(SUPPORTED_FIXTURE_TICKERS))
        raise ValueError(
            f"Ticker '{normalized}' is not supported in offline fixture mode; "
            f"available fixtures: {supported}"
        )
    return normalized


def _build_annual_facts(
    ticker: str,
    accession_prefix: str,
    period_month_day: str,
    filed_month_day: str,
    yearly_metrics: dict[int, dict[str, tuple[float, str]]],
) -> list[FinancialFact]:
    facts: list[FinancialFact] = []
    for fy, metrics in sorted(yearly_metrics.items()):
        period_end = f"{fy}-{period_month_day}"
        filed_at = f"{fy}-{filed_month_day}"
        accession_no = f"{accession_prefix}-{str(fy)[2:]}-000001"
        for metric, (value, unit) in sorted(metrics.items()):
            facts.append(
                FinancialFact(
                    ticker=ticker,
                    metric=metric,
                    fiscal_year=fy,
                    fiscal_period="FY",
                    period_end=period_end,
                    filed_at=filed_at,
                    accession_no=accession_no,
                    value=value,
                    unit=unit,
                    cache_record_id="",
                )
            )
    return facts


def _build_price_bars(
    ticker: str,
    start_price: float,
    end_price: float,
    base_volume: int,
    count: int = 60,
    end_date: date = date(2026, 11, 27),
) -> list[PriceBar]:
    bars: list[PriceBar] = []
    trading_days: list[date] = []
    cursor = end_date
    while len(trading_days) < count:
        if cursor.weekday() < 5:
            trading_days.append(cursor)
        cursor -= timedelta(days=1)
    trading_days.reverse()

    for idx, trade_day in enumerate(trading_days):
        progress = idx / max(1, count - 1)
        trend = start_price + (end_price - start_price) * progress
        wave = math.sin(idx * 0.45) * (start_price * 0.012)
        close = round(max(1.0, trend + wave), 2)
        open_px = round(max(1.0, close * (1.0 - 0.004 * math.cos(idx))), 2)
        high_px = round(max(open_px, close) * 1.008, 2)
        low_px = round(min(open_px, close) * 0.992, 2)
        volume = int(base_volume * (1.0 + 0.15 * math.sin(idx * 0.7)))
        bars.append(
            PriceBar(
                ticker=ticker,
                trade_date=trade_day.isoformat(),
                open=open_px,
                high=high_px,
                low=low_px,
                close=close,
                adj_close=close,
                volume=volume,
                cache_record_id="",
            )
        )
    return bars


_MSFT_YEARLY_METRICS: dict[int, dict[str, tuple[float, str]]] = {
    2021: {
        "revenue": (168_088_000_000.0, "USD"),
        "operating_income": (69_916_000_000.0, "USD"),
        "net_income": (61_271_000_000.0, "USD"),
        "operating_cash_flow": (76_740_000_000.0, "USD"),
        "capex": (20_622_000_000.0, "USD"),
        "depreciation_amortization": (11_686_000_000.0, "USD"),
        "interest_expense": (2_346_000_000.0, "USD"),
        "stock_based_comp": (6_118_000_000.0, "USD"),
        "total_debt": (67_775_000_000.0, "USD"),
        "cash_and_equivalents": (130_334_000_000.0, "USD"),
        "shareholders_equity": (141_988_000_000.0, "USD"),
        "shares_diluted": (7_608_000_000.0, "shares"),
    },
    2022: {
        "revenue": (198_270_000_000.0, "USD"),
        "operating_income": (83_383_000_000.0, "USD"),
        "net_income": (72_738_000_000.0, "USD"),
        "operating_cash_flow": (89_035_000_000.0, "USD"),
        "capex": (23_886_000_000.0, "USD"),
        "depreciation_amortization": (14_460_000_000.0, "USD"),
        "interest_expense": (2_063_000_000.0, "USD"),
        "stock_based_comp": (7_502_000_000.0, "USD"),
        "total_debt": (61_270_000_000.0, "USD"),
        "cash_and_equivalents": (104_757_000_000.0, "USD"),
        "shareholders_equity": (166_542_000_000.0, "USD"),
        "shares_diluted": (7_540_000_000.0, "shares"),
    },
    2023: {
        "revenue": (211_915_000_000.0, "USD"),
        "operating_income": (88_523_000_000.0, "USD"),
        "net_income": (72_361_000_000.0, "USD"),
        "operating_cash_flow": (87_582_000_000.0, "USD"),
        "capex": (28_107_000_000.0, "USD"),
        "depreciation_amortization": (13_861_000_000.0, "USD"),
        "interest_expense": (1_968_000_000.0, "USD"),
        "stock_based_comp": (9_611_000_000.0, "USD"),
        "total_debt": (59_965_000_000.0, "USD"),
        "cash_and_equivalents": (111_262_000_000.0, "USD"),
        "shareholders_equity": (206_223_000_000.0, "USD"),
        "shares_diluted": (7_472_000_000.0, "shares"),
    },
    2024: {
        "revenue": (245_122_000_000.0, "USD"),
        "operating_income": (109_433_000_000.0, "USD"),
        "net_income": (88_136_000_000.0, "USD"),
        "operating_cash_flow": (118_548_000_000.0, "USD"),
        "capex": (44_477_000_000.0, "USD"),
        "depreciation_amortization": (22_287_000_000.0, "USD"),
        "interest_expense": (2_935_000_000.0, "USD"),
        "stock_based_comp": (10_734_000_000.0, "USD"),
        "total_debt": (67_127_000_000.0, "USD"),
        "cash_and_equivalents": (75_543_000_000.0, "USD"),
        "shareholders_equity": (268_477_000_000.0, "USD"),
        "shares_diluted": (7_469_000_000.0, "shares"),
    },
    2025: {
        "revenue": (281_724_000_000.0, "USD"),
        "operating_income": (128_528_000_000.0, "USD"),
        "net_income": (101_832_000_000.0, "USD"),
        "operating_cash_flow": (136_162_000_000.0, "USD"),
        "capex": (51_980_000_000.0, "USD"),
        "depreciation_amortization": (24_800_000_000.0, "USD"),
        "interest_expense": (2_385_000_000.0, "USD"),
        "stock_based_comp": (11_850_000_000.0, "USD"),
        "total_debt": (59_500_000_000.0, "USD"),
        "cash_and_equivalents": (78_400_000_000.0, "USD"),
        "shareholders_equity": (295_000_000_000.0, "USD"),
        "shares_diluted": (7_430_000_000.0, "shares"),
    },
}

_VETO_YEARLY_METRICS: dict[int, dict[str, tuple[float, str]]] = {
    2021: {
        "revenue": (1_450_000_000.0, "USD"),
        "operating_income": (118_000_000.0, "USD"),
        "net_income": (56_000_000.0, "USD"),
        "operating_cash_flow": (62_000_000.0, "USD"),
        "capex": (58_000_000.0, "USD"),
        "depreciation_amortization": (42_000_000.0, "USD"),
        "interest_expense": (48_000_000.0, "USD"),
        "stock_based_comp": (115_000_000.0, "USD"),
        "total_debt": (780_000_000.0, "USD"),
        "cash_and_equivalents": (130_000_000.0, "USD"),
        "shareholders_equity": (490_000_000.0, "USD"),
        "shares_diluted": (80_000_000.0, "shares"),
    },
    2022: {
        "revenue": (1_380_000_000.0, "USD"),
        "operating_income": (95_000_000.0, "USD"),
        "net_income": (48_000_000.0, "USD"),
        "operating_cash_flow": (40_000_000.0, "USD"),
        "capex": (60_000_000.0, "USD"),
        "depreciation_amortization": (44_000_000.0, "USD"),
        "interest_expense": (62_000_000.0, "USD"),
        "stock_based_comp": (128_000_000.0, "USD"),
        "total_debt": (920_000_000.0, "USD"),
        "cash_and_equivalents": (95_000_000.0, "USD"),
        "shareholders_equity": (460_000_000.0, "USD"),
        "shares_diluted": (92_000_000.0, "shares"),
    },
    2023: {
        "revenue": (1_240_000_000.0, "USD"),
        "operating_income": (68_000_000.0, "USD"),
        "net_income": (38_000_000.0, "USD"),
        "operating_cash_flow": (20_000_000.0, "USD"),
        "capex": (62_000_000.0, "USD"),
        "depreciation_amortization": (45_000_000.0, "USD"),
        "interest_expense": (74_000_000.0, "USD"),
        "stock_based_comp": (136_000_000.0, "USD"),
        "total_debt": (1_040_000_000.0, "USD"),
        "cash_and_equivalents": (72_000_000.0, "USD"),
        "shareholders_equity": (410_000_000.0, "USD"),
        "shares_diluted": (108_000_000.0, "shares"),
    },
    2024: {
        "revenue": (1_120_000_000.0, "USD"),
        "operating_income": (48_000_000.0, "USD"),
        "net_income": (26_000_000.0, "USD"),
        "operating_cash_flow": (-12_000_000.0, "USD"),
        "capex": (64_000_000.0, "USD"),
        "depreciation_amortization": (45_000_000.0, "USD"),
        "interest_expense": (84_000_000.0, "USD"),
        "stock_based_comp": (142_000_000.0, "USD"),
        "total_debt": (1_120_000_000.0, "USD"),
        "cash_and_equivalents": (55_000_000.0, "USD"),
        "shareholders_equity": (360_000_000.0, "USD"),
        "shares_diluted": (129_000_000.0, "shares"),
    },
    2025: {
        "revenue": (980_000_000.0, "USD"),
        "operating_income": (32_000_000.0, "USD"),
        "net_income": (18_000_000.0, "USD"),
        "operating_cash_flow": (-35_000_000.0, "USD"),
        "capex": (65_000_000.0, "USD"),
        "depreciation_amortization": (45_000_000.0, "USD"),
        "interest_expense": (92_000_000.0, "USD"),
        "stock_based_comp": (145_000_000.0, "USD"),
        "total_debt": (1_180_000_000.0, "USD"),
        "cash_and_equivalents": (45_000_000.0, "USD"),
        "shareholders_equity": (310_000_000.0, "USD"),
        "shares_diluted": (158_000_000.0, "shares"),
    },
}


class FixtureFilingsProvider:
    """Offline fixture provider for SEC 10-K filing sections."""

    provider_name = "fixture_sec_edgar"

    def fetch_filings(self, ticker: str) -> FilingsFetchResult:
        symbol = _require_supported_ticker(ticker)
        if symbol == "MSFT":
            sections = [
                (
                    "Item 1A. Risk Factors",
                    "Competition in cloud infrastructure and enterprise AI remains intense, "
                    "requiring sustained capital expenditures in data center capacity while "
                    "maintaining strong balance-sheet liquidity and investment-grade credit.",
                ),
                (
                    "Item 7. MD&A - Cloud & Operating Results",
                    "Intelligent Cloud revenue increased 21% year over year driven by Azure "
                    "workloads and enterprise software renewals, expanding operating margins "
                    "to 45.6% with $84.2 billion in free cash flow generation.",
                ),
                (
                    "Item 7. Liquidity and Capital Resources",
                    "Cash, cash equivalents, and short-term investments totaled $78.4 billion "
                    "against $59.5 billion of long-term debt, leaving Microsoft in a net cash "
                    "position with ample capacity to fund dividends and share repurchases.",
                ),
                (
                    "Item 8. Financial Statement Footnotes",
                    "Revenue is recognized upon transfer of control under ASC 606. Unearned "
                    "revenue and remaining performance obligations expanded across commercial "
                    "cloud commitments with clean audit opinion and no material weaknesses.",
                ),
            ]
            company_name = "Microsoft Corporation"
            cik = "0000789019"
            accession = "0000950170-25-000001"
            as_of_date = "2025-06-30"
            filed_at = "2025-07-30"
        else:
            sections = [
                (
                    "Item 1A. Risk Factors - Liquidity & Refinancing",
                    "Recurring operating cash outflows and upcoming senior secured debt "
                    "maturities restrict capital flexibility. Continued equity issuance under "
                    "at-the-market facilities has caused substantial shareholder dilution.",
                ),
                (
                    "Item 7. MD&A - Revenue Contraction",
                    "Annual revenue declined 12.5% to $980 million as legacy enterprise "
                    "contracts churned. Operating income fell to $32 million against $92 "
                    "million of annual interest expense, compressing interest coverage to 0.35x.",
                ),
                (
                    "Item 8. Note 2 - Going Concern and Liquidity",
                    "Management evaluated conditions and concluded there is substantial doubt "
                    "about the Company's ability to continue as a going concern within twelve "
                    "months without debt restructuring or additional dilutive financing.",
                ),
                (
                    "Item 8. Note 9 - Receivables and Cash Flow Divergence",
                    "Extended customer payment terms and capitalized implementation costs "
                    "produced GAAP net income of $18 million despite negative operating cash "
                    "flow of -$35 million and free cash flow of -$100 million.",
                ),
            ]
            company_name = "VeroTech Distressed Holdings Inc."
            cik = "0000999991"
            accession = "0000999991-25-000001"
            as_of_date = "2025-12-31"
            filed_at = "2026-03-02"

        chunks = [
            FilingChunk(
                cache_record_id="",
                ticker=symbol,
                form_type="10-K",
                section_title=title,
                filed_at=filed_at,
                chunk_index=idx,
                content=body,
            )
            for idx, (title, body) in enumerate(sections)
        ]
        return FilingsFetchResult(
            as_of_date=as_of_date,
            filed_at=filed_at,
            endpoint_or_accession=accession,
            raw_json={
                "ticker": symbol,
                "company_name": company_name,
                "cik": cik,
                "form": "10-K",
                "accession_no": accession,
                "fixture": True,
            },
            summary_text=f"Offline fixture 10-K for {symbol} ({len(chunks)} sections)",
            company_name=company_name,
            cik=cik,
            chunks=chunks,
        )


class FixtureFundamentalsProvider:
    """Offline fixture provider for 5-year point-in-time XBRL facts."""

    provider_name = "fixture_sec_xbrl"

    def fetch_fundamentals(self, ticker: str) -> FundamentalsFetchResult:
        symbol = _require_supported_ticker(ticker)
        if symbol == "MSFT":
            facts = _build_annual_facts(
                ticker="MSFT",
                accession_prefix="0000950170",
                period_month_day="06-30",
                filed_month_day="07-30",
                yearly_metrics=_MSFT_YEARLY_METRICS,
            )
            as_of_date = "2025-06-30"
            filed_at = "2025-07-30"
            endpoint = "fixture/companyfacts/CIK0000789019.json"
        else:
            facts = _build_annual_facts(
                ticker="VETO",
                accession_prefix="0000999991",
                period_month_day="12-31",
                filed_month_day="03-02",
                yearly_metrics=_VETO_YEARLY_METRICS,
            )
            # Align filed_at year to fy+1 for December fiscal year-end filings
            facts = [
                fact.model_copy(update={"filed_at": f"{fact.fiscal_year + 1}-03-02"})
                for fact in facts
            ]
            as_of_date = "2025-12-31"
            filed_at = "2026-03-02"
            endpoint = "fixture/companyfacts/CIK0000999991.json"

        return FundamentalsFetchResult(
            as_of_date=as_of_date,
            filed_at=filed_at,
            endpoint_or_accession=endpoint,
            raw_json={"ticker": symbol, "fact_count": len(facts), "fixture": True},
            summary_text=f"Offline fixture XBRL fundamentals for {symbol} ({len(facts)} facts)",
            facts=facts,
        )


class FixturePriceProvider:
    """Offline fixture provider for daily EOD price bars."""

    provider_name = "fixture_tiingo"

    def fetch_prices(self, ticker: str, start_date: str | None = None) -> PricesFetchResult:
        symbol = _require_supported_ticker(ticker)
        if symbol == "MSFT":
            bars = _build_price_bars(
                "MSFT", start_price=398.0, end_price=425.0, base_volume=21_000_000
            )
        else:
            bars = _build_price_bars("VETO", start_price=12.4, end_price=8.4, base_volume=4_800_000)
        if start_date:
            bars = [bar for bar in bars if bar.trade_date >= start_date]
        as_of = bars[-1].trade_date if bars else "2026-11-27"
        return PricesFetchResult(
            as_of_date=as_of,
            endpoint_or_accession=f"/fixture/tiingo/daily/{symbol}/prices",
            raw_json={"ticker": symbol, "bar_count": len(bars), "fixture": True},
            summary_text=f"Offline fixture EOD prices for {symbol} ({len(bars)} bars)",
            bars=bars,
        )


class FixtureNewsProvider:
    """Offline fixture provider for company news and spot quotes."""

    provider_name = "fixture_finnhub"

    def fetch_news(self, ticker: str) -> NewsFetchResult:
        symbol = _require_supported_ticker(ticker)
        if symbol == "MSFT":
            items = [
                NewsItem(
                    provider_article_id="msft-101",
                    ticker="MSFT",
                    headline=(
                        "Enterprise cloud backlog climbs as AI infrastructure utilization scales"
                    ),
                    summary=(
                        "Commercial remaining performance obligations reached record levels "
                        "with disciplined opex."
                    ),
                    source="FixtureWire",
                    url="https://example.invalid/msft/cloud-backlog",
                    published_at="2026-11-26T15:30:00Z",
                ),
                NewsItem(
                    provider_article_id="msft-102",
                    ticker="MSFT",
                    headline=(
                        "Microsoft affirms quarterly dividend and multi-year capital return program"
                    ),
                    summary=(
                        "Net cash balance sheet supports continued buybacks alongside "
                        "data-center CapEx."
                    ),
                    source="FixtureWire",
                    url="https://example.invalid/msft/capital-return",
                    published_at="2026-11-21T13:15:00Z",
                ),
                NewsItem(
                    provider_article_id="msft-103",
                    ticker="MSFT",
                    headline="Productivity suite ARPU expands across enterprise E5 seat upgrades",
                    summary=(
                        "Gross margins held steady despite accelerated GPU server depreciation."
                    ),
                    source="FixtureWire",
                    url="https://example.invalid/msft/arpu-expansion",
                    published_at="2026-11-15T18:00:00Z",
                ),
            ]
        else:
            items = [
                NewsItem(
                    provider_article_id="veto-201",
                    ticker="VETO",
                    headline=(
                        "VeroTech flags going-concern warning ahead of 2027 debt maturity wall"
                    ),
                    summary=(
                        "Auditors highlighted covenant headroom compression and negative "
                        "free cash flow."
                    ),
                    source="FixtureWire",
                    url="https://example.invalid/veto/going-concern",
                    published_at="2026-11-25T16:45:00Z",
                ),
                NewsItem(
                    provider_article_id="veto-202",
                    ticker="VETO",
                    headline=(
                        "VeroTech expands at-the-market equity shelf, deepening share dilution"
                    ),
                    summary=(
                        "Proceeds earmarked for working capital and senior credit facility "
                        "interest payments."
                    ),
                    source="FixtureWire",
                    url="https://example.invalid/veto/atm-equity",
                    published_at="2026-11-18T12:00:00Z",
                ),
            ]
        return NewsFetchResult(
            as_of_date="2026-11-27",
            endpoint_or_accession="/fixture/company-news",
            raw_json=[item.model_dump() for item in items],
            summary_text=f"Offline fixture news for {symbol} ({len(items)} articles)",
            items=items,
        )

    def fetch_quote(self, ticker: str) -> QuoteFetchResult:
        symbol = _require_supported_ticker(ticker)
        price = 425.0 if symbol == "MSFT" else 8.4
        quote = QuoteSnapshot(
            ticker=symbol,
            price=price,
            as_of_date="2026-11-27",
            source=self.provider_name,
        )
        return QuoteFetchResult(
            as_of_date="2026-11-27",
            endpoint_or_accession="/fixture/quote",
            raw_json={"c": price, "fixture": True},
            summary_text=f"Offline fixture spot quote for {symbol}: {price:.2f}",
            quote=quote,
        )


class FixtureMacroProvider:
    """Offline fixture provider for FRED macro series."""

    provider_name = "fixture_fred"

    def fetch_macro(self, series_ids: list[str] | None = None) -> MacroFetchResult:
        requested = {s.strip().upper() for s in (series_ids or DEFAULT_MACRO_SERIES) if s.strip()}
        all_observations: list[MacroObservation] = [
            MacroObservation(
                series_id="DGS10",
                obs_date="2026-11-26",
                realtime_start="2026-11-27",
                value=4.25,
                cache_record_id="",
            ),
            MacroObservation(
                series_id="FEDFUNDS",
                obs_date="2026-11-01",
                realtime_start="2026-11-27",
                value=4.50,
                cache_record_id="",
            ),
            MacroObservation(
                series_id="CPIAUCSL",
                obs_date="2026-10-01",
                realtime_start="2026-11-27",
                value=316.40,
                cache_record_id="",
            ),
        ]
        filtered = [obs for obs in all_observations if obs.series_id in requested]
        raw_map: dict[str, Any] = {obs.series_id: obs.value for obs in filtered}
        return MacroFetchResult(
            as_of_date="2026-11-26",
            endpoint_or_accession="/fixture/fred/series/observations",
            raw_json=raw_map,
            summary_text=f"Offline fixture FRED macro ({len(filtered)} observations)",
            observations=filtered,
        )
