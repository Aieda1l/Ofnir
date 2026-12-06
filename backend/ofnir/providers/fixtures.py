"""Deterministic offline fixture providers for zero-key end-to-end verification and discovery."""

from __future__ import annotations

import math
from dataclasses import dataclass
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
    BusinessModelType,
    CorporateAction,
    FilingChunk,
    FilingMetadata,
    FinancialFact,
    InsiderTransaction,
    MacroObservation,
    PriceBar,
)


@dataclass(frozen=True)
class _FixtureProfile:
    ticker: str
    cik: str
    company_name: str
    sector: str
    industry: str
    business_model: BusinessModelType
    fiscal_year_end_mmdd: str
    period_month_day: str
    filed_month_day: str
    accession_prefix: str
    start_price: float
    end_price: float
    spot_price: float
    base_volume: int
    wave_amp: float
    wave_freq: float
    dividend_per_share: float
    yearly_metrics: dict[int, dict[str, tuple[float, str]]]
    sections: list[tuple[str, str]]
    news: list[tuple[str, str, str, str]]
    insider_buys: list[tuple[str, str, str, float, float]]


_MSFT_YEARLY: dict[int, dict[str, tuple[float, str]]] = {
    2021: {
        "revenue": (168_088_000_000.0, "USD"),
        "cost_of_revenue": (52_232_000_000.0, "USD"),
        "gross_profit": (115_856_000_000.0, "USD"),
        "operating_income": (69_916_000_000.0, "USD"),
        "net_income": (61_271_000_000.0, "USD"),
        "operating_cash_flow": (76_740_000_000.0, "USD"),
        "capex": (20_622_000_000.0, "USD"),
        "depreciation_amortization": (11_686_000_000.0, "USD"),
        "interest_expense": (2_346_000_000.0, "USD"),
        "stock_based_comp": (6_118_000_000.0, "USD"),
        "dividends_paid": (16_521_000_000.0, "USD"),
        "share_repurchases": (27_385_000_000.0, "USD"),
        "short_term_debt": (8_072_000_000.0, "USD"),
        "long_term_debt": (50_074_000_000.0, "USD"),
        "lease_liabilities": (9_629_000_000.0, "USD"),
        "total_debt": (67_775_000_000.0, "USD"),
        "cash_and_equivalents": (14_224_000_000.0, "USD"),
        "short_term_investments": (116_110_000_000.0, "USD"),
        "cash_and_short_term_investments": (130_334_000_000.0, "USD"),
        "accounts_receivable": (38_043_000_000.0, "USD"),
        "current_assets": (184_406_000_000.0, "USD"),
        "total_assets": (333_779_000_000.0, "USD"),
        "current_liabilities": (88_657_000_000.0, "USD"),
        "total_liabilities": (191_791_000_000.0, "USD"),
        "retained_earnings": (57_055_000_000.0, "USD"),
        "shareholders_equity": (141_988_000_000.0, "USD"),
        "shares_diluted": (7_608_000_000.0, "shares"),
        "common_shares_outstanding": (7_519_000_000.0, "shares"),
    },
    2022: {
        "revenue": (198_270_000_000.0, "USD"),
        "cost_of_revenue": (62_650_000_000.0, "USD"),
        "gross_profit": (135_620_000_000.0, "USD"),
        "operating_income": (83_383_000_000.0, "USD"),
        "net_income": (72_738_000_000.0, "USD"),
        "operating_cash_flow": (89_035_000_000.0, "USD"),
        "capex": (23_886_000_000.0, "USD"),
        "depreciation_amortization": (14_460_000_000.0, "USD"),
        "interest_expense": (2_063_000_000.0, "USD"),
        "stock_based_comp": (7_502_000_000.0, "USD"),
        "dividends_paid": (18_135_000_000.0, "USD"),
        "share_repurchases": (32_696_000_000.0, "USD"),
        "short_term_debt": (2_749_000_000.0, "USD"),
        "long_term_debt": (47_032_000_000.0, "USD"),
        "lease_liabilities": (11_489_000_000.0, "USD"),
        "total_debt": (61_270_000_000.0, "USD"),
        "cash_and_equivalents": (13_931_000_000.0, "USD"),
        "short_term_investments": (90_826_000_000.0, "USD"),
        "cash_and_short_term_investments": (104_757_000_000.0, "USD"),
        "accounts_receivable": (44_261_000_000.0, "USD"),
        "current_assets": (169_684_000_000.0, "USD"),
        "total_assets": (364_840_000_000.0, "USD"),
        "current_liabilities": (95_082_000_000.0, "USD"),
        "total_liabilities": (198_298_000_000.0, "USD"),
        "retained_earnings": (84_281_000_000.0, "USD"),
        "shareholders_equity": (166_542_000_000.0, "USD"),
        "shares_diluted": (7_540_000_000.0, "shares"),
        "common_shares_outstanding": (7_464_000_000.0, "shares"),
    },
    2023: {
        "revenue": (211_915_000_000.0, "USD"),
        "cost_of_revenue": (65_863_000_000.0, "USD"),
        "gross_profit": (146_052_000_000.0, "USD"),
        "operating_income": (88_523_000_000.0, "USD"),
        "net_income": (72_361_000_000.0, "USD"),
        "operating_cash_flow": (87_582_000_000.0, "USD"),
        "capex": (28_107_000_000.0, "USD"),
        "depreciation_amortization": (13_861_000_000.0, "USD"),
        "interest_expense": (1_968_000_000.0, "USD"),
        "stock_based_comp": (9_611_000_000.0, "USD"),
        "dividends_paid": (19_800_000_000.0, "USD"),
        "share_repurchases": (22_245_000_000.0, "USD"),
        "short_term_debt": (5_247_000_000.0, "USD"),
        "long_term_debt": (41_990_000_000.0, "USD"),
        "lease_liabilities": (12_728_000_000.0, "USD"),
        "total_debt": (59_965_000_000.0, "USD"),
        "cash_and_equivalents": (34_704_000_000.0, "USD"),
        "short_term_investments": (76_558_000_000.0, "USD"),
        "cash_and_short_term_investments": (111_262_000_000.0, "USD"),
        "accounts_receivable": (48_688_000_000.0, "USD"),
        "current_assets": (184_257_000_000.0, "USD"),
        "total_assets": (411_976_000_000.0, "USD"),
        "current_liabilities": (104_149_000_000.0, "USD"),
        "total_liabilities": (205_753_000_000.0, "USD"),
        "retained_earnings": (118_848_000_000.0, "USD"),
        "shareholders_equity": (206_223_000_000.0, "USD"),
        "shares_diluted": (7_472_000_000.0, "shares"),
        "common_shares_outstanding": (7_432_000_000.0, "shares"),
    },
    2024: {
        "revenue": (245_122_000_000.0, "USD"),
        "cost_of_revenue": (74_114_000_000.0, "USD"),
        "gross_profit": (171_008_000_000.0, "USD"),
        "operating_income": (109_433_000_000.0, "USD"),
        "net_income": (88_136_000_000.0, "USD"),
        "operating_cash_flow": (118_548_000_000.0, "USD"),
        "capex": (44_477_000_000.0, "USD"),
        "depreciation_amortization": (22_287_000_000.0, "USD"),
        "interest_expense": (2_935_000_000.0, "USD"),
        "stock_based_comp": (10_734_000_000.0, "USD"),
        "dividends_paid": (21_771_000_000.0, "USD"),
        "share_repurchases": (17_254_000_000.0, "USD"),
        "short_term_debt": (2_249_000_000.0, "USD"),
        "long_term_debt": (49_378_000_000.0, "USD"),
        "lease_liabilities": (15_500_000_000.0, "USD"),
        "total_debt": (67_127_000_000.0, "USD"),
        "cash_and_equivalents": (18_315_000_000.0, "USD"),
        "short_term_investments": (57_228_000_000.0, "USD"),
        "cash_and_short_term_investments": (75_543_000_000.0, "USD"),
        "accounts_receivable": (56_924_000_000.0, "USD"),
        "current_assets": (159_734_000_000.0, "USD"),
        "total_assets": (512_163_000_000.0, "USD"),
        "current_liabilities": (125_286_000_000.0, "USD"),
        "total_liabilities": (243_686_000_000.0, "USD"),
        "retained_earnings": (173_144_000_000.0, "USD"),
        "shareholders_equity": (268_477_000_000.0, "USD"),
        "shares_diluted": (7_469_000_000.0, "shares"),
        "common_shares_outstanding": (7_434_000_000.0, "shares"),
    },
    2025: {
        "revenue": (281_724_000_000.0, "USD"),
        "cost_of_revenue": (84_517_000_000.0, "USD"),
        "gross_profit": (197_207_000_000.0, "USD"),
        "operating_income": (128_528_000_000.0, "USD"),
        "net_income": (101_832_000_000.0, "USD"),
        "operating_cash_flow": (136_162_000_000.0, "USD"),
        "capex": (51_980_000_000.0, "USD"),
        "depreciation_amortization": (24_800_000_000.0, "USD"),
        "interest_expense": (2_385_000_000.0, "USD"),
        "stock_based_comp": (11_850_000_000.0, "USD"),
        "dividends_paid": (24_100_000_000.0, "USD"),
        "share_repurchases": (19_400_000_000.0, "USD"),
        "short_term_debt": (3_000_000_000.0, "USD"),
        "long_term_debt": (41_500_000_000.0, "USD"),
        "lease_liabilities": (15_000_000_000.0, "USD"),
        "total_debt": (59_500_000_000.0, "USD"),
        "cash_and_equivalents": (22_400_000_000.0, "USD"),
        "short_term_investments": (56_000_000_000.0, "USD"),
        "cash_and_short_term_investments": (78_400_000_000.0, "USD"),
        "accounts_receivable": (62_100_000_000.0, "USD"),
        "current_assets": (172_000_000_000.0, "USD"),
        "total_assets": (548_000_000_000.0, "USD"),
        "current_liabilities": (129_000_000_000.0, "USD"),
        "total_liabilities": (253_000_000_000.0, "USD"),
        "retained_earnings": (221_000_000_000.0, "USD"),
        "shareholders_equity": (295_000_000_000.0, "USD"),
        "shares_diluted": (7_430_000_000.0, "shares"),
        "common_shares_outstanding": (7_402_000_000.0, "shares"),
    },
}

_VETO_YEARLY: dict[int, dict[str, tuple[float, str]]] = {
    2021: {
        "revenue": (1_450_000_000.0, "USD"),
        "cost_of_revenue": (890_000_000.0, "USD"),
        "gross_profit": (560_000_000.0, "USD"),
        "operating_income": (118_000_000.0, "USD"),
        "net_income": (56_000_000.0, "USD"),
        "operating_cash_flow": (62_000_000.0, "USD"),
        "capex": (58_000_000.0, "USD"),
        "depreciation_amortization": (42_000_000.0, "USD"),
        "interest_expense": (48_000_000.0, "USD"),
        "stock_based_comp": (115_000_000.0, "USD"),
        "short_term_debt": (120_000_000.0, "USD"),
        "long_term_debt": (660_000_000.0, "USD"),
        "total_debt": (780_000_000.0, "USD"),
        "cash_and_equivalents": (130_000_000.0, "USD"),
        "accounts_receivable": (260_000_000.0, "USD"),
        "current_assets": (490_000_000.0, "USD"),
        "total_assets": (1_680_000_000.0, "USD"),
        "current_liabilities": (420_000_000.0, "USD"),
        "total_liabilities": (1_190_000_000.0, "USD"),
        "retained_earnings": (120_000_000.0, "USD"),
        "shareholders_equity": (490_000_000.0, "USD"),
        "shares_diluted": (80_000_000.0, "shares"),
        "common_shares_outstanding": (79_000_000.0, "shares"),
    },
    2022: {
        "revenue": (1_380_000_000.0, "USD"),
        "cost_of_revenue": (880_000_000.0, "USD"),
        "gross_profit": (500_000_000.0, "USD"),
        "operating_income": (95_000_000.0, "USD"),
        "net_income": (48_000_000.0, "USD"),
        "operating_cash_flow": (40_000_000.0, "USD"),
        "capex": (60_000_000.0, "USD"),
        "depreciation_amortization": (44_000_000.0, "USD"),
        "interest_expense": (62_000_000.0, "USD"),
        "stock_based_comp": (128_000_000.0, "USD"),
        "short_term_debt": (170_000_000.0, "USD"),
        "long_term_debt": (750_000_000.0, "USD"),
        "total_debt": (920_000_000.0, "USD"),
        "cash_and_equivalents": (95_000_000.0, "USD"),
        "accounts_receivable": (290_000_000.0, "USD"),
        "current_assets": (470_000_000.0, "USD"),
        "total_assets": (1_760_000_000.0, "USD"),
        "current_liabilities": (510_000_000.0, "USD"),
        "total_liabilities": (1_300_000_000.0, "USD"),
        "retained_earnings": (80_000_000.0, "USD"),
        "shareholders_equity": (460_000_000.0, "USD"),
        "shares_diluted": (92_000_000.0, "shares"),
        "common_shares_outstanding": (91_000_000.0, "shares"),
    },
    2023: {
        "revenue": (1_240_000_000.0, "USD"),
        "cost_of_revenue": (830_000_000.0, "USD"),
        "gross_profit": (410_000_000.0, "USD"),
        "operating_income": (68_000_000.0, "USD"),
        "net_income": (38_000_000.0, "USD"),
        "operating_cash_flow": (20_000_000.0, "USD"),
        "capex": (62_000_000.0, "USD"),
        "depreciation_amortization": (45_000_000.0, "USD"),
        "interest_expense": (74_000_000.0, "USD"),
        "stock_based_comp": (136_000_000.0, "USD"),
        "short_term_debt": (240_000_000.0, "USD"),
        "long_term_debt": (800_000_000.0, "USD"),
        "total_debt": (1_040_000_000.0, "USD"),
        "cash_and_equivalents": (72_000_000.0, "USD"),
        "accounts_receivable": (315_000_000.0, "USD"),
        "current_assets": (445_000_000.0, "USD"),
        "total_assets": (1_820_000_000.0, "USD"),
        "current_liabilities": (590_000_000.0, "USD"),
        "total_liabilities": (1_410_000_000.0, "USD"),
        "retained_earnings": (20_000_000.0, "USD"),
        "shareholders_equity": (410_000_000.0, "USD"),
        "shares_diluted": (108_000_000.0, "shares"),
        "common_shares_outstanding": (107_000_000.0, "shares"),
    },
    2024: {
        "revenue": (1_120_000_000.0, "USD"),
        "cost_of_revenue": (790_000_000.0, "USD"),
        "gross_profit": (330_000_000.0, "USD"),
        "operating_income": (48_000_000.0, "USD"),
        "net_income": (26_000_000.0, "USD"),
        "operating_cash_flow": (-12_000_000.0, "USD"),
        "capex": (64_000_000.0, "USD"),
        "depreciation_amortization": (45_000_000.0, "USD"),
        "interest_expense": (84_000_000.0, "USD"),
        "stock_based_comp": (142_000_000.0, "USD"),
        "short_term_debt": (310_000_000.0, "USD"),
        "long_term_debt": (810_000_000.0, "USD"),
        "total_debt": (1_120_000_000.0, "USD"),
        "cash_and_equivalents": (55_000_000.0, "USD"),
        "accounts_receivable": (340_000_000.0, "USD"),
        "current_assets": (425_000_000.0, "USD"),
        "total_assets": (1_860_000_000.0, "USD"),
        "current_liabilities": (680_000_000.0, "USD"),
        "total_liabilities": (1_500_000_000.0, "USD"),
        "retained_earnings": (-45_000_000.0, "USD"),
        "shareholders_equity": (360_000_000.0, "USD"),
        "shares_diluted": (129_000_000.0, "shares"),
        "common_shares_outstanding": (127_000_000.0, "shares"),
    },
    2025: {
        "revenue": (980_000_000.0, "USD"),
        "cost_of_revenue": (725_000_000.0, "USD"),
        "gross_profit": (255_000_000.0, "USD"),
        "operating_income": (32_000_000.0, "USD"),
        "net_income": (18_000_000.0, "USD"),
        "operating_cash_flow": (-35_000_000.0, "USD"),
        "capex": (65_000_000.0, "USD"),
        "depreciation_amortization": (45_000_000.0, "USD"),
        "interest_expense": (92_000_000.0, "USD"),
        "stock_based_comp": (145_000_000.0, "USD"),
        "short_term_debt": (420_000_000.0, "USD"),
        "long_term_debt": (760_000_000.0, "USD"),
        "total_debt": (1_180_000_000.0, "USD"),
        "cash_and_equivalents": (45_000_000.0, "USD"),
        "accounts_receivable": (355_000_000.0, "USD"),
        "current_assets": (410_000_000.0, "USD"),
        "total_assets": (1_890_000_000.0, "USD"),
        "current_liabilities": (790_000_000.0, "USD"),
        "total_liabilities": (1_580_000_000.0, "USD"),
        "retained_earnings": (-120_000_000.0, "USD"),
        "shareholders_equity": (310_000_000.0, "USD"),
        "shares_diluted": (158_000_000.0, "shares"),
        "common_shares_outstanding": (155_000_000.0, "shares"),
    },
}


def _scale_yearly(
    base: dict[str, tuple[float, str]],
    growth_rates: list[float],
    years: list[int],
    debt_growth: float = 0.0,
    share_growth: float = -0.01,
) -> dict[int, dict[str, tuple[float, str]]]:
    out: dict[int, dict[str, tuple[float, str]]] = {}
    rev_factor = 1.0
    debt_factor = 1.0
    share_factor = 1.0
    for idx, fy in enumerate(years):
        if idx > 0:
            rev_factor *= 1.0 + growth_rates[idx - 1]
            debt_factor *= 1.0 + debt_growth
            share_factor *= 1.0 + share_growth
        row: dict[str, tuple[float, str]] = {}
        for metric, (val, unit) in base.items():
            if metric in {"shares_diluted", "common_shares_outstanding"}:
                row[metric] = (round(val * share_factor, 2), unit)
            elif metric in {"short_term_debt", "long_term_debt", "lease_liabilities", "total_debt"}:
                row[metric] = (round(val * debt_factor, 2), unit)
            else:
                row[metric] = (round(val * rev_factor, 2), unit)
        out[fy] = row
    return out


_YEARS = [2021, 2022, 2023, 2024, 2025]

_COST_YEARLY = _scale_yearly(
    {
        "revenue": (195_929_000_000.0, "USD"),
        "cost_of_revenue": (170_684_000_000.0, "USD"),
        "gross_profit": (25_245_000_000.0, "USD"),
        "operating_income": (6_708_000_000.0, "USD"),
        "net_income": (5_007_000_000.0, "USD"),
        "operating_cash_flow": (8_958_000_000.0, "USD"),
        "capex": (3_588_000_000.0, "USD"),
        "depreciation_amortization": (1_781_000_000.0, "USD"),
        "interest_expense": (171_000_000.0, "USD"),
        "stock_based_comp": (665_000_000.0, "USD"),
        "dividends_paid": (1_400_000_000.0, "USD"),
        "share_repurchases": (496_000_000.0, "USD"),
        "short_term_debt": (800_000_000.0, "USD"),
        "long_term_debt": (6_692_000_000.0, "USD"),
        "lease_liabilities": (2_500_000_000.0, "USD"),
        "total_debt": (9_992_000_000.0, "USD"),
        "cash_and_equivalents": (11_258_000_000.0, "USD"),
        "short_term_investments": (917_000_000.0, "USD"),
        "cash_and_short_term_investments": (12_175_000_000.0, "USD"),
        "accounts_receivable": (1_803_000_000.0, "USD"),
        "inventory": (14_215_000_000.0, "USD"),
        "current_assets": (29_505_000_000.0, "USD"),
        "total_assets": (59_268_000_000.0, "USD"),
        "current_liabilities": (29_441_000_000.0, "USD"),
        "total_liabilities": (41_190_000_000.0, "USD"),
        "retained_earnings": (11_666_000_000.0, "USD"),
        "shareholders_equity": (18_078_000_000.0, "USD"),
        "shares_diluted": (444_000_000.0, "shares"),
        "common_shares_outstanding": (443_000_000.0, "shares"),
    },
    growth_rates=[0.11, 0.08, 0.07, 0.08],
    years=_YEARS,
    debt_growth=-0.03,
    share_growth=-0.002,
)

_ACME_YEARLY = _scale_yearly(
    {
        "revenue": (4_200_000_000.0, "USD"),
        "cost_of_revenue": (2_520_000_000.0, "USD"),
        "gross_profit": (1_680_000_000.0, "USD"),
        "operating_income": (640_000_000.0, "USD"),
        "net_income": (460_000_000.0, "USD"),
        "operating_cash_flow": (610_000_000.0, "USD"),
        "capex": (140_000_000.0, "USD"),
        "depreciation_amortization": (130_000_000.0, "USD"),
        "interest_expense": (42_000_000.0, "USD"),
        "stock_based_comp": (28_000_000.0, "USD"),
        "dividends_paid": (110_000_000.0, "USD"),
        "share_repurchases": (190_000_000.0, "USD"),
        "short_term_debt": (90_000_000.0, "USD"),
        "long_term_debt": (810_000_000.0, "USD"),
        "lease_liabilities": (100_000_000.0, "USD"),
        "total_debt": (1_000_000_000.0, "USD"),
        "cash_and_equivalents": (520_000_000.0, "USD"),
        "accounts_receivable": (580_000_000.0, "USD"),
        "inventory": (410_000_000.0, "USD"),
        "current_assets": (1_620_000_000.0, "USD"),
        "total_assets": (4_450_000_000.0, "USD"),
        "current_liabilities": (780_000_000.0, "USD"),
        "total_liabilities": (2_150_000_000.0, "USD"),
        "retained_earnings": (1_650_000_000.0, "USD"),
        "shareholders_equity": (2_300_000_000.0, "USD"),
        "shares_diluted": (105_000_000.0, "shares"),
        "common_shares_outstanding": (104_000_000.0, "shares"),
    },
    growth_rates=[0.09, 0.08, 0.10, 0.09],
    years=_YEARS,
    debt_growth=-0.06,
    share_growth=-0.025,
)

_JPM_YEARLY = _scale_yearly(
    {
        "revenue": (121_649_000_000.0, "USD"),
        "gross_profit": (121_649_000_000.0, "USD"),
        "operating_income": (56_000_000_000.0, "USD"),
        "net_income": (46_500_000_000.0, "USD"),
        "operating_cash_flow": (42_000_000_000.0, "USD"),
        "capex": (4_500_000_000.0, "USD"),
        "interest_expense": (18_000_000_000.0, "USD"),
        "stock_based_comp": (2_800_000_000.0, "USD"),
        "dividends_paid": (12_000_000_000.0, "USD"),
        "share_repurchases": (15_000_000_000.0, "USD"),
        "short_term_debt": (80_000_000_000.0, "USD"),
        "long_term_debt": (310_000_000_000.0, "USD"),
        "total_debt": (390_000_000_000.0, "USD"),
        "cash_and_equivalents": (520_000_000_000.0, "USD"),
        "total_assets": (3_740_000_000_000.0, "USD"),
        "total_liabilities": (3_446_000_000_000.0, "USD"),
        "retained_earnings": (270_000_000_000.0, "USD"),
        "shareholders_equity": (294_000_000_000.0, "USD"),
        "shares_diluted": (2_980_000_000.0, "shares"),
        "common_shares_outstanding": (2_950_000_000.0, "shares"),
    },
    growth_rates=[0.06, 0.09, 0.07, 0.05],
    years=_YEARS,
    debt_growth=0.02,
    share_growth=-0.015,
)

_NOVA_YEARLY = _scale_yearly(
    {
        "revenue": (1_100_000_000.0, "USD"),
        "cost_of_revenue": (240_000_000.0, "USD"),
        "gross_profit": (860_000_000.0, "USD"),
        "operating_income": (85_000_000.0, "USD"),
        "net_income": (62_000_000.0, "USD"),
        "operating_cash_flow": (260_000_000.0, "USD"),
        "capex": (48_000_000.0, "USD"),
        "depreciation_amortization": (35_000_000.0, "USD"),
        "interest_expense": (12_000_000.0, "USD"),
        "stock_based_comp": (145_000_000.0, "USD"),
        "short_term_debt": (20_000_000.0, "USD"),
        "long_term_debt": (380_000_000.0, "USD"),
        "total_debt": (400_000_000.0, "USD"),
        "cash_and_equivalents": (920_000_000.0, "USD"),
        "accounts_receivable": (210_000_000.0, "USD"),
        "current_assets": (1_220_000_000.0, "USD"),
        "total_assets": (2_100_000_000.0, "USD"),
        "current_liabilities": (480_000_000.0, "USD"),
        "total_liabilities": (980_000_000.0, "USD"),
        "retained_earnings": (120_000_000.0, "USD"),
        "shareholders_equity": (1_120_000_000.0, "USD"),
        "shares_diluted": (180_000_000.0, "shares"),
        "common_shares_outstanding": (172_000_000.0, "shares"),
    },
    growth_rates=[0.24, 0.22, 0.20, 0.19],
    years=_YEARS,
    debt_growth=0.0,
    share_growth=0.032,
)

_TRAP_YEARLY = _scale_yearly(
    {
        "revenue": (3_200_000_000.0, "USD"),
        "cost_of_revenue": (2_150_000_000.0, "USD"),
        "gross_profit": (1_050_000_000.0, "USD"),
        "operating_income": (290_000_000.0, "USD"),
        "net_income": (170_000_000.0, "USD"),
        "operating_cash_flow": (210_000_000.0, "USD"),
        "capex": (165_000_000.0, "USD"),
        "depreciation_amortization": (120_000_000.0, "USD"),
        "interest_expense": (68_000_000.0, "USD"),
        "stock_based_comp": (35_000_000.0, "USD"),
        "short_term_debt": (150_000_000.0, "USD"),
        "long_term_debt": (1_250_000_000.0, "USD"),
        "total_debt": (1_400_000_000.0, "USD"),
        "cash_and_equivalents": (210_000_000.0, "USD"),
        "accounts_receivable": (540_000_000.0, "USD"),
        "inventory": (480_000_000.0, "USD"),
        "current_assets": (1_280_000_000.0, "USD"),
        "total_assets": (3_600_000_000.0, "USD"),
        "current_liabilities": (890_000_000.0, "USD"),
        "total_liabilities": (2_450_000_000.0, "USD"),
        "retained_earnings": (620_000_000.0, "USD"),
        "shareholders_equity": (1_150_000_000.0, "USD"),
        "shares_diluted": (110_000_000.0, "shares"),
        "common_shares_outstanding": (109_000_000.0, "shares"),
    },
    growth_rates=[-0.06, -0.07, -0.08, -0.09],
    years=_YEARS,
    debt_growth=0.06,
    share_growth=0.015,
)

_PLD_YEARLY = _scale_yearly(
    {
        "revenue": (5_400_000_000.0, "USD"),
        "cost_of_revenue": (1_450_000_000.0, "USD"),
        "gross_profit": (3_950_000_000.0, "USD"),
        "operating_income": (2_450_000_000.0, "USD"),
        "net_income": (1_950_000_000.0, "USD"),
        "operating_cash_flow": (3_550_000_000.0, "USD"),
        "capex": (750_000_000.0, "USD"),
        "depreciation_amortization": (1_650_000_000.0, "USD"),
        "interest_expense": (490_000_000.0, "USD"),
        "stock_based_comp": (95_000_000.0, "USD"),
        "dividends_paid": (2_500_000_000.0, "USD"),
        "short_term_debt": (800_000_000.0, "USD"),
        "long_term_debt": (21_200_000_000.0, "USD"),
        "total_debt": (22_000_000_000.0, "USD"),
        "cash_and_equivalents": (850_000_000.0, "USD"),
        "total_assets": (74_000_000_000.0, "USD"),
        "total_liabilities": (29_000_000_000.0, "USD"),
        "retained_earnings": (3_400_000_000.0, "USD"),
        "shareholders_equity": (45_000_000_000.0, "USD"),
        "shares_diluted": (760_000_000.0, "shares"),
        "common_shares_outstanding": (756_000_000.0, "shares"),
    },
    growth_rates=[0.09, 0.08, 0.07, 0.07],
    years=_YEARS,
    debt_growth=0.03,
    share_growth=0.008,
)


_PROFILES: dict[str, _FixtureProfile] = {
    "MSFT": _FixtureProfile(
        ticker="MSFT",
        cik="0000789019",
        company_name="Microsoft Corporation",
        sector="Technology",
        industry="Prepackaged Software",
        business_model="software",
        fiscal_year_end_mmdd="0630",
        period_month_day="06-30",
        filed_month_day="07-30",
        accession_prefix="0000950170",
        start_price=365.0,
        end_price=425.0,
        spot_price=425.0,
        base_volume=22_000_000,
        wave_amp=0.014,
        wave_freq=0.35,
        dividend_per_share=0.83,
        yearly_metrics=_MSFT_YEARLY,
        sections=[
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
                "against $59.5 billion of total debt, leaving Microsoft in a net cash "
                "position with ample capacity to fund dividends and share repurchases.",
            ),
            (
                "Item 8. Financial Statement Footnotes",
                "Revenue is recognized upon transfer of control under ASC 606. Unearned "
                "revenue and remaining performance obligations expanded across commercial "
                "cloud commitments with clean audit opinion and no material weaknesses.",
            ),
        ],
        news=[
            (
                "msft-101",
                "Microsoft Azure commercial bookings climb on enterprise cloud migrations",
                "Remaining performance obligations reached record levels with durable margins.",
                "2026-11-24T15:30:00Z",
            ),
            (
                "msft-102",
                "Microsoft affirms quarterly dividend and multi-year capital return program",
                "Net cash balance sheet supports buybacks alongside data-center CapEx.",
                "2026-11-21T13:15:00Z",
            ),
            (
                "msft-103",
                "Productivity suite ARPU expands across enterprise E5 seat upgrades",
                "Gross margins held steady despite accelerated GPU server depreciation.",
                "2026-11-15T18:00:00Z",
            ),
        ],
        insider_buys=[
            ("2026-10-15", "Satya Nadella", "CEO", 12_000.0, 412.5),
        ],
    ),
    "VETO": _FixtureProfile(
        ticker="VETO",
        cik="0001999001",
        company_name="VeroTech Systems Inc.",
        sector="Technology",
        industry="Legacy Enterprise Systems",
        business_model="distressed",
        fiscal_year_end_mmdd="1231",
        period_month_day="12-31",
        filed_month_day="03-01",
        accession_prefix="0001999001",
        start_price=19.5,
        end_price=8.4,
        spot_price=8.4,
        base_volume=3_400_000,
        wave_amp=0.045,
        wave_freq=0.55,
        dividend_per_share=0.0,
        yearly_metrics=_VETO_YEARLY,
        sections=[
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
                "Item 8. Note 2 - Going Concern & Liquidity",
                "Management concluded there is substantial doubt about the company's "
                "ability to continue as a going concern within twelve months following "
                "covenant waivers and negative operating cash flow of -$35 million.",
            ),
        ],
        news=[
            (
                "veto-201",
                "VeroTech flags going-concern warning ahead of 2027 debt maturity wall",
                "Auditors highlighted covenant headroom compression and negative FCF.",
                "2026-11-25T16:45:00Z",
            ),
            (
                "veto-202",
                "VeroTech expands at-the-market equity shelf, deepening share dilution",
                "Proceeds earmarked for working capital and senior credit facility interest.",
                "2026-11-18T12:00:00Z",
            ),
        ],
        insider_buys=[],
    ),
    "COST": _FixtureProfile(
        ticker="COST",
        cik="0000909832",
        company_name="Costco Wholesale Corporation",
        sector="Consumer Staples",
        industry="Warehouse Clubs",
        business_model="operating",
        fiscal_year_end_mmdd="0831",
        period_month_day="08-31",
        filed_month_day="10-08",
        accession_prefix="0000909832",
        start_price=740.0,
        end_price=885.0,
        spot_price=885.0,
        base_volume=1_900_000,
        wave_amp=0.012,
        wave_freq=0.3,
        dividend_per_share=1.16,
        yearly_metrics=_COST_YEARLY,
        sections=[
            (
                "Item 7. MD&A - Membership & Renewal Economics",
                "Membership renewal rates exceeded 92% in North America with disciplined "
                "merchandise margin caps and rapid inventory turns supporting high ROIC.",
            ),
        ],
        news=[
            (
                "cost-301",
                "Costco comparable warehouse sales rise on steady traffic and private label mix",
                "Membership fee income grew steadily with minimal promotional pressure.",
                "2026-11-22T14:00:00Z",
            ),
        ],
        insider_buys=[
            ("2026-10-20", "Ron Vachris", "CEO", 2_500.0, 860.0),
        ],
    ),
    "ACME": _FixtureProfile(
        ticker="ACME",
        cik="0001888100",
        company_name="Acme Precision Industrials Inc.",
        sector="Industrials",
        industry="Industrial Machinery",
        business_model="operating",
        fiscal_year_end_mmdd="1231",
        period_month_day="12-31",
        filed_month_day="02-25",
        accession_prefix="0001888100",
        start_price=68.0,
        end_price=82.0,
        spot_price=82.0,
        base_volume=1_650_000,
        wave_amp=0.018,
        wave_freq=0.4,
        dividend_per_share=0.40,
        yearly_metrics=_ACME_YEARLY,
        sections=[
            (
                "Item 7. MD&A - Aftermarket Parts & Backlog",
                "Recurring aftermarket service revenue reached 48% of sales with steady "
                "free cash flow conversion, deleveraging, and consistent share buybacks.",
            ),
        ],
        news=[
            (
                "acme-401",
                "Acme Precision lifts full-year free cash flow guidance on automation orders",
                "Industrial backlog rose 11% year over year while net debt declined.",
                "2026-11-20T13:00:00Z",
            ),
        ],
        insider_buys=[
            ("2026-11-05", "Elena Vance", "CFO", 15_000.0, 79.5),
            ("2026-11-08", "Marcus Lind", "Director", 10_000.0, 80.2),
        ],
    ),
    "JPM": _FixtureProfile(
        ticker="JPM",
        cik="0000019617",
        company_name="JPMorgan Chase & Co.",
        sector="Financials",
        industry="National Commercial Banks",
        business_model="bank",
        fiscal_year_end_mmdd="1231",
        period_month_day="12-31",
        filed_month_day="02-18",
        accession_prefix="0000019617",
        start_price=190.0,
        end_price=228.0,
        spot_price=228.0,
        base_volume=8_500_000,
        wave_amp=0.016,
        wave_freq=0.38,
        dividend_per_share=1.25,
        yearly_metrics=_JPM_YEARLY,
        sections=[
            (
                "Item 7. MD&A - Capital & Credit Quality",
                "CET1 capital ratio remained well above regulatory minimums with healthy "
                "return on tangible common equity and disciplined credit reserve coverage.",
            ),
        ],
        news=[
            (
                "jpm-501",
                "JPMorgan net interest income resilience offsets normalization in credit cards",
                "Fortress balance sheet supports dividend growth and steady share buybacks.",
                "2026-11-23T14:30:00Z",
            ),
        ],
        insider_buys=[],
    ),
    "NOVA": _FixtureProfile(
        ticker="NOVA",
        cik="0001888200",
        company_name="NovaCloud Analytics Inc.",
        sector="Technology",
        industry="Cloud Software",
        business_model="software",
        fiscal_year_end_mmdd="0131",
        period_month_day="01-31",
        filed_month_day="03-22",
        accession_prefix="0001888200",
        start_price=52.0,
        end_price=64.0,
        spot_price=64.0,
        base_volume=2_800_000,
        wave_amp=0.028,
        wave_freq=0.5,
        dividend_per_share=0.0,
        yearly_metrics=_NOVA_YEARLY,
        sections=[
            (
                "Item 7. MD&A - Net Dollar Retention & SBC",
                "Subscription revenue grew 19% with 78% gross margins, though stock-based "
                "compensation remains elevated relative to operating income.",
            ),
        ],
        news=[
            (
                "nova-601",
                "NovaCloud posts 118% net retention as enterprise data modules expand",
                "Operating leverage improved while management targets lower SBC dilution.",
                "2026-11-19T16:00:00Z",
            ),
        ],
        insider_buys=[],
    ),
    "TRAP": _FixtureProfile(
        ticker="TRAP",
        cik="0001888300",
        company_name="LegacyRetail Holdings Corp.",
        sector="Consumer Discretionary",
        industry="Specialty Retail",
        business_model="operating",
        fiscal_year_end_mmdd="1231",
        period_month_day="12-31",
        filed_month_day="02-28",
        accession_prefix="0001888300",
        start_price=24.0,
        end_price=14.5,
        spot_price=14.5,
        base_volume=1_900_000,
        wave_amp=0.03,
        wave_freq=0.45,
        dividend_per_share=0.0,
        yearly_metrics=_TRAP_YEARLY,
        sections=[
            (
                "Item 7. MD&A - Comparable Store Decline",
                "Multi-year revenue contraction and rising leverage compressed operating "
                "margins despite low headline earnings multiples.",
            ),
        ],
        news=[
            (
                "trap-701",
                "LegacyRetail trims store footprint amid persistent e-commerce share loss",
                "Low P/E multiple masks eroding cash flow and rising debt load.",
                "2026-11-17T15:00:00Z",
            ),
        ],
        insider_buys=[],
    ),
    "PLD": _FixtureProfile(
        ticker="PLD",
        cik="0001045609",
        company_name="Prologis Industrial REIT",
        sector="Real Estate",
        industry="Industrial REITs",
        business_model="reit",
        fiscal_year_end_mmdd="1231",
        period_month_day="12-31",
        filed_month_day="02-20",
        accession_prefix="0001045609",
        start_price=112.0,
        end_price=124.0,
        spot_price=124.0,
        base_volume=3_100_000,
        wave_amp=0.015,
        wave_freq=0.33,
        dividend_per_share=0.96,
        yearly_metrics=_PLD_YEARLY,
        sections=[
            (
                "Item 7. MD&A - Occupancy & Funds From Operations",
                "Portfolio occupancy averaged 96.8% with mark-to-market lease spreads "
                "supporting steady funds from operations and dividend coverage.",
            ),
        ],
        news=[
            (
                "pld-801",
                "Prologis reports steady logistics leasing spreads across coastal hubs",
                "High occupancy and laddered debt maturities cushion rate volatility.",
                "2026-11-21T11:30:00Z",
            ),
        ],
        insider_buys=[],
    ),
}

SUPPORTED_FIXTURE_TICKERS: set[str] = set(_PROFILES)


def _require_profile(ticker: str) -> _FixtureProfile:
    normalized = ticker.strip().upper()
    profile = _PROFILES.get(normalized)
    if profile is None:
        supported = ", ".join(sorted(SUPPORTED_FIXTURE_TICKERS))
        raise ValueError(
            f"Ticker '{normalized}' is not supported in offline fixture mode; "
            f"available fixtures: {supported}"
        )
    return profile


def _build_annual_facts(profile: _FixtureProfile) -> list[FinancialFact]:
    facts: list[FinancialFact] = []
    for fy, metrics in sorted(profile.yearly_metrics.items()):
        period_end = f"{fy}-{profile.period_month_day}"
        filed_at = (
            f"{fy + (1 if profile.period_month_day == '12-31' else 0)}-{profile.filed_month_day}"
        )
        accession_no = f"{profile.accession_prefix}-{str(fy)[2:]}-000001"
        for metric, (value, unit) in sorted(metrics.items()):
            facts.append(
                FinancialFact(
                    ticker=profile.ticker,
                    metric=metric,
                    fiscal_year=fy,
                    fiscal_period="FY",
                    period_end=period_end,
                    filed_at=filed_at,
                    accession_no=accession_no,
                    value=value,
                    unit=unit,
                    cache_record_id="",
                    form_type="10-K",
                    xbrl_tag=f"fixture:{metric}",
                    is_derived=False,
                    currency="USD",
                )
            )
    return facts


def _build_price_bars(
    profile: _FixtureProfile,
    count: int = 260,
    end_date: date = date(2026, 11, 27),
) -> tuple[list[PriceBar], list[CorporateAction]]:
    bars: list[PriceBar] = []
    actions: list[CorporateAction] = []
    trading_days: list[date] = []
    cursor = end_date
    while len(trading_days) < count:
        if cursor.weekday() < 5:
            trading_days.append(cursor)
        cursor -= timedelta(days=1)
    trading_days.reverse()

    for idx, trade_day in enumerate(trading_days):
        progress = idx / max(1, count - 1)
        trend = profile.start_price + (profile.end_price - profile.start_price) * progress
        wave = math.sin(idx * profile.wave_freq) * (profile.start_price * profile.wave_amp)
        close = round(max(1.0, trend + wave), 2)
        open_px = round(max(1.0, close * (1.0 - 0.004 * math.cos(idx))), 2)
        high_px = round(max(open_px, close) * 1.008, 2)
        low_px = round(min(open_px, close) * 0.992, 2)
        volume = int(profile.base_volume * (1.0 + 0.15 * math.sin(idx * 0.7)))
        div_cash = (
            profile.dividend_per_share
            if (profile.dividend_per_share > 0 and idx in {60, 125, 190, 250})
            else 0.0
        )
        bars.append(
            PriceBar(
                ticker=profile.ticker,
                trade_date=trade_day.isoformat(),
                open=open_px,
                high=high_px,
                low=low_px,
                close=close,
                adj_close=close,
                volume=volume,
                cache_record_id="",
                split_factor=1.0,
                div_cash=div_cash,
            )
        )
        if div_cash > 0:
            actions.append(
                CorporateAction(
                    ticker=profile.ticker,
                    ex_date=trade_day.isoformat(),
                    action_type="dividend",
                    ratio_or_amount=div_cash,
                    details={"source": "fixture_tiingo"},
                )
            )
    return bars, actions


class FixtureFilingsProvider:
    """Offline fixture provider for multi-form SEC filings, chunks, and Form 4 rows."""

    provider_name = "fixture_sec_edgar"

    def fetch_filings(self, ticker: str) -> FilingsFetchResult:
        profile = _require_profile(ticker)
        latest_fy = max(profile.yearly_metrics)
        report_date = f"{latest_fy}-{profile.period_month_day}"
        filed_year = latest_fy + (1 if profile.period_month_day == "12-31" else 0)
        filed_at = f"{filed_year}-{profile.filed_month_day}"
        accession = f"{profile.accession_prefix}-{str(latest_fy)[2:]}-000001"

        filings = [
            FilingMetadata(
                accession_no=accession,
                ticker=profile.ticker,
                cik=profile.cik,
                form_type="10-K",
                filed_at=filed_at,
                accepted_at=f"{filed_at}T16:15:00Z",
                report_date=report_date,
                primary_document=f"{profile.ticker.lower()}-10k.htm",
                is_amendment=False,
                description="Annual Report",
            ),
            FilingMetadata(
                accession_no=f"{profile.accession_prefix}-26-000010",
                ticker=profile.ticker,
                cik=profile.cik,
                form_type="10-Q",
                filed_at="2026-10-30",
                accepted_at="2026-10-30T16:10:00Z",
                report_date="2026-09-30",
                primary_document=f"{profile.ticker.lower()}-10q.htm",
                is_amendment=False,
                description="Quarterly Report",
            ),
            FilingMetadata(
                accession_no=f"{profile.accession_prefix}-26-000015",
                ticker=profile.ticker,
                cik=profile.cik,
                form_type="8-K",
                filed_at="2026-10-28",
                accepted_at="2026-10-28T20:05:00Z",
                report_date="2026-10-28",
                primary_document=f"{profile.ticker.lower()}-8k.htm",
                is_amendment=False,
                items=["2.02", "9.01"],
                description="Earnings Release",
            ),
        ]
        chunks = [
            FilingChunk(
                cache_record_id="",
                ticker=profile.ticker,
                form_type="10-K",
                section_title=title,
                filed_at=filed_at,
                chunk_index=idx,
                content=body,
                accession_no=accession,
            )
            for idx, (title, body) in enumerate(profile.sections)
        ]
        insider_txns = [
            InsiderTransaction(
                ticker=profile.ticker,
                accession_no=f"{profile.accession_prefix}-26-0009{idx:02d}",
                filed_at=txn_date,
                transaction_date=txn_date,
                insider_name=name,
                insider_title=title,
                is_officer=(title != "Director"),
                is_director=(title == "Director"),
                transaction_code="P",
                shares=shares,
                price_per_share=price,
                is_direct=True,
            )
            for idx, (txn_date, name, title, shares, price) in enumerate(profile.insider_buys)
        ]
        return FilingsFetchResult(
            as_of_date=report_date,
            filed_at=filed_at,
            endpoint_or_accession=accession,
            raw_json={
                "ticker": profile.ticker,
                "company_name": profile.company_name,
                "cik": profile.cik,
                "sector": profile.sector,
                "industry": profile.industry,
                "business_model": profile.business_model,
                "form": "10-K",
                "accession_no": accession,
                "filed_at": filed_at,
                "fixture": True,
            },
            summary_text=f"Offline fixture SEC filings for {profile.ticker} ({len(chunks)} chunks)",
            company_name=profile.company_name,
            cik=profile.cik,
            sector=profile.sector,
            industry=profile.industry,
            business_model=profile.business_model,
            fiscal_year_end_mmdd=profile.fiscal_year_end_mmdd,
            filings=filings,
            chunks=chunks,
            insider_transactions=insider_txns,
        )


class FixtureFundamentalsProvider:
    """Offline fixture provider for 5-year point-in-time XBRL fundamentals."""

    provider_name = "fixture_sec_xbrl"

    def fetch_fundamentals(self, ticker: str) -> FundamentalsFetchResult:
        profile = _require_profile(ticker)
        facts = _build_annual_facts(profile)
        latest_filed = max(f.filed_at for f in facts)
        latest_period = max(f.period_end for f in facts)
        return FundamentalsFetchResult(
            as_of_date=latest_period,
            filed_at=latest_filed,
            endpoint_or_accession=f"fixture/companyfacts/{profile.ticker}.json",
            raw_json={"ticker": profile.ticker, "fact_count": len(facts), "fixture": True},
            summary_text=f"Offline fixture XBRL facts for {profile.ticker} ({len(facts)} facts)",
            facts=facts,
        )


class FixturePriceProvider:
    """Offline fixture provider for 260-day EOD price history and dividends."""

    provider_name = "fixture_tiingo"

    def fetch_prices(self, ticker: str, start_date: str | None = None) -> PricesFetchResult:
        profile = _require_profile(ticker)
        bars, actions = _build_price_bars(profile)
        if start_date is not None:
            bars = [bar for bar in bars if bar.trade_date >= start_date]
            actions = [act for act in actions if act.ex_date >= start_date]
        as_of = bars[-1].trade_date if bars else "2026-11-27"
        return PricesFetchResult(
            as_of_date=as_of,
            endpoint_or_accession=f"/fixture/tiingo/{profile.ticker}/prices",
            raw_json={"ticker": profile.ticker, "bar_count": len(bars), "fixture": True},
            summary_text=f"Offline fixture EOD prices for {profile.ticker} ({len(bars)} bars)",
            bars=bars,
            corporate_actions=actions,
        )


class FixtureNewsProvider:
    """Offline fixture provider for Finnhub news and spot quotes."""

    provider_name = "fixture_finnhub"

    def fetch_news(self, ticker: str) -> NewsFetchResult:
        profile = _require_profile(ticker)
        items = [
            NewsItem(
                provider_article_id=art_id,
                ticker=profile.ticker,
                headline=headline,
                summary=summary,
                source="FixtureWire",
                url=f"https://example.invalid/{profile.ticker.lower()}/{art_id}",
                published_at=published_at,
            )
            for art_id, headline, summary, published_at in profile.news
        ]
        return NewsFetchResult(
            as_of_date="2026-11-27",
            endpoint_or_accession="/fixture/company-news",
            raw_json=[item.model_dump() for item in items],
            summary_text=f"Offline fixture news for {profile.ticker} ({len(items)} articles)",
            items=items,
        )

    def fetch_quote(self, ticker: str) -> QuoteFetchResult:
        profile = _require_profile(ticker)
        quote = QuoteSnapshot(
            ticker=profile.ticker,
            price=profile.spot_price,
            as_of_date="2026-11-27",
            source=self.provider_name,
        )
        return QuoteFetchResult(
            as_of_date="2026-11-27",
            endpoint_or_accession="/fixture/quote",
            raw_json={"c": profile.spot_price, "fixture": True},
            summary_text=(
                f"Offline fixture spot quote for {profile.ticker}: {profile.spot_price:.2f}"
            ),
            quote=quote,
        )


class FixtureMacroProvider:
    """Offline fixture provider for multi-series FRED macro indicators."""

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
                series_id="DGS2",
                obs_date="2026-11-26",
                realtime_start="2026-11-27",
                value=4.05,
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
            MacroObservation(
                series_id="BAMLH0A0HYM2",
                obs_date="2026-11-26",
                realtime_start="2026-11-27",
                value=3.35,
                cache_record_id="",
            ),
            MacroObservation(
                series_id="UNRATE",
                obs_date="2026-10-01",
                realtime_start="2026-11-27",
                value=4.10,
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
