"""Phase B tests: deterministic fundamentals, forensics, momentum, and valuation."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
from ofnir.config import Settings
from ofnir.providers.fixtures import SUPPORTED_FIXTURE_TICKERS
from ofnir.providers.service import DataIngestionService
from ofnir.quant import (
    ValuationAssumptions,
    compute_price_momentum,
    compute_quant_metrics,
    compute_valuation,
    solve_reverse_dcf_growth,
)
from ofnir.quant.valuation import _enterprise_value_from_fcf
from ofnir.storage.db import init_db
from ofnir.storage.models import FinancialFact, PriceBar
from ofnir.storage.repository import StorageRepository


def _make_fact(
    ticker: str,
    metric: str,
    value: float,
    *,  # keyword-only
    fy: int,
    fp: str = "FY",
    period_end: str,
    filed_at: str,
) -> FinancialFact:
    return FinancialFact(
        ticker=ticker,
        metric=metric,
        value=value,
        unit="USD",
        fiscal_year=fy,
        fiscal_period=fp,
        period_end=period_end,
        filed_at=filed_at,
        accession_no=f"0000000001-{fy}-{fp}",
        cache_record_id="test_cache_1",
    )


def _make_price_series(
    ticker: str,
    start: date,
    days: int,
    start_price: float,
    daily_growth: float,
) -> list[PriceBar]:
    bars: list[PriceBar] = []
    px = start_price
    cur = start
    for _ in range(days):
        while cur.weekday() >= 5:
            cur += timedelta(days=1)
        bars.append(
            PriceBar(
                ticker=ticker,
                trade_date=cur.isoformat(),
                open=round(px * 0.995, 4),
                high=round(px * 1.01, 4),
                low=round(px * 0.99, 4),
                close=round(px, 4),
                adj_close=round(px, 4),
                volume=1_000_000,
                cache_record_id="test_px_1",
            )
        )
        px *= 1.0 + daily_growth
        cur += timedelta(days=1)
    return bars


def test_golden_reference_accounting_and_forensics() -> None:
    """Verify ROIC, margins, Piotroski F, Altman Z, Beneish M, and Sloan accruals."""
    facts: list[FinancialFact] = []
    yearly = [
        (
            2024,
            "2024-12-31",
            "2025-02-15",
            {
                "revenue": 1000.0,
                "cost_of_revenue": 400.0,
                "gross_profit": 600.0,
                "operating_income": 200.0,
                "net_income": 150.0,
                "income_tax_expense": 40.0,
                "pretax_income": 190.0,
                "interest_expense": 10.0,
                "depreciation_amortization": 40.0,
                "operating_cash_flow": 180.0,
                "capex": 50.0,
                "free_cash_flow": 130.0,
                "stock_based_comp": 20.0,
                "cash_and_equivalents": 200.0,
                "short_term_investments": 50.0,
                "accounts_receivable": 100.0,
                "current_assets": 450.0,
                "ppe_net": 300.0,
                "total_assets": 1000.0,
                "current_liabilities": 200.0,
                "short_term_debt": 20.0,
                "long_term_debt": 180.0,
                "total_debt": 200.0,
                "total_liabilities": 400.0,
                "shareholders_equity": 600.0,
                "retained_earnings": 350.0,
                "sga_expense": 150.0,
                "shares_diluted": 100.0,
                "common_shares_outstanding": 98.0,
            },
        ),
        (
            2025,
            "2025-12-31",
            "2026-02-15",
            {
                "revenue": 1200.0,
                "cost_of_revenue": 444.0,
                "gross_profit": 756.0,
                "operating_income": 264.0,
                "net_income": 200.0,
                "income_tax_expense": 54.0,
                "pretax_income": 254.0,
                "interest_expense": 10.0,
                "depreciation_amortization": 44.0,
                "operating_cash_flow": 250.0,
                "capex": 60.0,
                "free_cash_flow": 190.0,
                "stock_based_comp": 20.0,
                "cash_and_equivalents": 300.0,
                "short_term_investments": 50.0,
                "accounts_receivable": 110.0,
                "current_assets": 560.0,
                "ppe_net": 320.0,
                "total_assets": 1150.0,
                "current_liabilities": 210.0,
                "short_term_debt": 15.0,
                "long_term_debt": 165.0,
                "total_debt": 180.0,
                "total_liabilities": 390.0,
                "shareholders_equity": 760.0,
                "retained_earnings": 500.0,
                "sga_expense": 170.0,
                "shares_diluted": 98.0,
                "common_shares_outstanding": 96.0,
            },
        ),
    ]
    for fy, pend, filed, metrics in yearly:
        for name, val in metrics.items():
            facts.append(_make_fact("GOLD", name, val, fy=fy, period_end=pend, filed_at=filed))

    bars = _make_price_series("GOLD", date(2025, 1, 2), 260, 20.0, 0.001)
    report = compute_quant_metrics("GOLD", facts, bars, business_model="operating")

    assert report.reporting_basis == "FY"
    assert report.latest_fiscal_year == 2025
    assert report.revenue_growth_1y == pytest.approx(0.20, rel=1e-4)
    assert report.gross_margin == pytest.approx(756.0 / 1200.0, rel=1e-4)
    assert report.operating_margin == pytest.approx(264.0 / 1200.0, rel=1e-4)
    assert report.sbc_adjusted_fcf == pytest.approx(170.0, rel=1e-4)
    expected_nopat = 264.0 * (1.0 - 54.0 / 254.0)
    expected_ic = 760.0 + 180.0 - (350.0 - 0.02 * 1200.0)
    assert report.roic == pytest.approx(expected_nopat / expected_ic, rel=1e-4)
    assert report.forensics.piotroski_f_score == 9
    assert report.forensics.altman_zone == "safe"
    assert report.forensics.beneish_m_score is not None
    assert report.forensics.beneish_manipulation_flag is False
    assert report.forensics.sloan_accruals_ratio == pytest.approx(-50.0 / 1075.0, rel=1e-3)


def test_ttm_upgrade_and_pit_as_of_cutoff() -> None:
    """Verify 4 standalone quarters newer than latest FY trigger TTM, respecting PIT."""
    facts = [
        _make_fact(
            "TTMX",
            "revenue",
            400.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
        _make_fact(
            "TTMX",
            "operating_income",
            80.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
        _make_fact(
            "TTMX",
            "net_income",
            60.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
        _make_fact(
            "TTMX",
            "operating_cash_flow",
            70.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
        _make_fact(
            "TTMX", "capex", 10.0, fy=2024, fp="FY", period_end="2024-12-31", filed_at="2025-02-10"
        ),
        _make_fact(
            "TTMX",
            "free_cash_flow",
            60.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
        _make_fact(
            "TTMX",
            "total_assets",
            500.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
        _make_fact(
            "TTMX",
            "shareholders_equity",
            300.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
        _make_fact(
            "TTMX",
            "shares_diluted",
            10.0,
            fy=2024,
            fp="FY",
            period_end="2024-12-31",
            filed_at="2025-02-10",
        ),
    ]
    quarters = [
        (2024, "Q4", "2024-12-31", "2025-02-10", 105.0),
        (2025, "Q1", "2025-03-31", "2025-05-05", 115.0),
        (2025, "Q2", "2025-06-30", "2025-08-05", 125.0),
        (2025, "Q3", "2025-09-30", "2025-11-05", 135.0),
    ]
    for fy, fp, pend, filed, rev in quarters:
        facts.append(
            _make_fact("TTMX", "revenue", rev, fy=fy, fp=fp, period_end=pend, filed_at=filed)
        )
        facts.append(
            _make_fact(
                "TTMX",
                "operating_income",
                rev * 0.25,
                fy=fy,
                fp=fp,
                period_end=pend,
                filed_at=filed,
            )
        )
        facts.append(
            _make_fact(
                "TTMX", "net_income", rev * 0.20, fy=fy, fp=fp, period_end=pend, filed_at=filed
            )
        )
        facts.append(
            _make_fact(
                "TTMX",
                "operating_cash_flow",
                rev * 0.22,
                fy=fy,
                fp=fp,
                period_end=pend,
                filed_at=filed,
            )
        )
        facts.append(
            _make_fact("TTMX", "capex", rev * 0.04, fy=fy, fp=fp, period_end=pend, filed_at=filed)
        )
        facts.append(
            _make_fact(
                "TTMX", "free_cash_flow", rev * 0.18, fy=fy, fp=fp, period_end=pend, filed_at=filed
            )
        )

    bars = _make_price_series("TTMX", date(2024, 12, 1), 260, 50.0, 0.0005)
    ttm_report = compute_quant_metrics("TTMX", facts, bars, as_of_date="2025-12-01")
    assert ttm_report.reporting_basis == "TTM"
    assert ttm_report.revenue == pytest.approx(105.0 + 115.0 + 125.0 + 135.0, rel=1e-4)

    pit_report = compute_quant_metrics("TTMX", facts, bars, as_of_date="2025-06-01")
    assert pit_report.reporting_basis == "FY"
    assert pit_report.revenue == pytest.approx(400.0, rel=1e-4)
    assert pit_report.momentum.latest_trade_date is not None
    assert pit_report.momentum.latest_trade_date <= "2025-06-01"


def test_price_momentum_and_drawdown_math() -> None:
    """Verify positive-trend momentum, volatility, and drawdown invariants."""
    bars = _make_price_series("MOMT", date(2025, 1, 2), 260, 100.0, 0.001)
    mom = compute_price_momentum(bars)
    assert mom.bars_count == 260
    assert mom.momentum_12_1m is not None and mom.momentum_12_1m > 0.20
    assert mom.momentum_6m is not None and mom.momentum_6m > 0.10
    assert mom.max_drawdown_1y == pytest.approx(0.0, abs=1e-6)
    assert mom.avg_daily_dollar_volume_20d is not None and mom.avg_daily_dollar_volume_20d > 1e8


@pytest.mark.parametrize(
    ("base_fcf", "target_ev", "discount_rate", "terminal_multiple", "years"),
    [
        (100.0, 2000.0, 0.10, 15.0, 5),
        (250.0, 3100.0, 0.09, 14.0, 5),
        (50.0, 1800.0, 0.11, 18.0, 7),
    ],
)
def test_reverse_dcf_round_trip_invariant(
    base_fcf: float,
    target_ev: float,
    discount_rate: float,
    terminal_multiple: float,
    years: int,
) -> None:
    """Implied FCF growth from bisection must reproduce target EV within 1e-4 relative error."""
    implied_g, converged = solve_reverse_dcf_growth(
        base_fcf=base_fcf,
        target_ev=target_ev,
        discount_rate=discount_rate,
        terminal_multiple=terminal_multiple,
        years=years,
    )
    assert converged is True
    assert implied_g is not None
    reconstructed = _enterprise_value_from_fcf(
        base_fcf, implied_g, discount_rate, terminal_multiple, years
    )
    assert abs(reconstructed - target_ev) / target_ev < 1e-4


def test_sector_aware_valuation_models_and_sensitivity_monotonicity(tmp_path: Path) -> None:
    """Verify sector valuation routing, 5x5 sensitivity monotonicity, and Monte Carlo seeding."""
    db_path = tmp_path / "val.db"
    init_db(db_path)
    repo = StorageRepository(db_path)
    svc = DataIngestionService(
        repo, Settings(ofnir_db_path=db_path, ofnir_offline_fixture_mode=True)
    )

    reports = {}
    for ticker in sorted(SUPPORTED_FIXTURE_TICKERS):
        bundle = svc.ingest_ticker(ticker, force_refresh=True)
        bm = bundle.security_master.business_model if bundle.security_master else "operating"
        quant = compute_quant_metrics(
            ticker=ticker,
            facts=bundle.financial_facts,
            price_bars=bundle.price_bars,
            business_model=bm,
            insider_transactions=bundle.insider_transactions,
        )
        reports[ticker] = (quant, compute_valuation(quant))

    assert reports["JPM"][1].primary_methodology == "residual_income_excess_return"
    assert reports["JPM"][1].reverse_dcf.applicable is False
    assert reports["JPM"][1].residual_income_per_share is not None

    assert reports["PLD"][1].primary_methodology == "reit_ffo_cap_rate"
    assert reports["PLD"][1].ffo_multiple_per_share is not None

    assert reports["VETO"][1].primary_methodology == "liquidation_recovery_floor"
    assert reports["VETO"][1].fair_value_base == 0.0

    msft_val = reports["MSFT"][1]
    assert msft_val.primary_methodology == "sbc_adjusted_dcf_and_ebit_blend"
    assert msft_val.business_quality_tier == "high"
    assert msft_val.valuation_tier == "expensive"
    assert len(msft_val.reverse_dcf.sensitivity_grid) == 25

    acme_q, acme_val = reports["ACME"]
    assert acme_val.business_quality_tier == "high"
    assert acme_val.valuation_tier == "undervalued"
    same_mult = [c for c in acme_val.reverse_dcf.sensitivity_grid if c.terminal_multiple == 15.0]
    same_mult.sort(key=lambda c: c.discount_rate)
    fvs = [c.fair_value_per_share for c in same_mult if c.fair_value_per_share is not None]
    assert len(fvs) == 5
    assert all(fvs[i] > fvs[i + 1] for i in range(len(fvs) - 1))

    assumptions = ValuationAssumptions(random_seed=123, monte_carlo_runs=250)
    mc1 = compute_valuation(acme_q, assumptions).monte_carlo
    mc2 = compute_valuation(acme_q, assumptions).monte_carlo
    assert mc1.model_dump() == mc2.model_dump()
    assert mc1.p10_price is not None and mc1.p90_price is not None
    assert mc1.p10_price <= (mc1.p50_price or 0.0) <= mc1.p90_price
