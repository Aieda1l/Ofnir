"""Pure-Python deterministic sector-aware valuation, Reverse-DCF, and scenario engine."""

from __future__ import annotations

import math
import random
from typing import Literal

from pydantic import BaseModel, Field

from ofnir.quant.fundamentals import FINANCIAL_MODELS, QuantMetricsReport


class ValuationAssumptions(BaseModel):
    """Explicit user- or macro-driven valuation assumptions."""

    discount_rate: float = Field(default=0.10, gt=0.02, lt=0.35)
    terminal_multiple: float = Field(default=15.0, gt=2.0, lt=50.0)
    terminal_growth_rate: float = Field(default=0.025, ge=-0.02, lt=0.06)
    projection_years: int = Field(default=5, ge=3, le=10)
    use_sbc_adjusted_fcf: bool = True
    risk_free_rate: float = Field(default=0.0425, ge=0.0, lt=0.15)
    equity_risk_premium: float = Field(default=0.05, gt=0.01, lt=0.12)
    monte_carlo_runs: int = Field(default=500, ge=50, le=5000)
    random_seed: int = 42


class SensitivityCell(BaseModel):
    """One cell in the 5x5 Reverse-DCF / Forward-DCF sensitivity grid."""

    discount_rate: float
    terminal_multiple: float
    implied_fcf_growth: float | None = None
    fair_value_per_share: float | None = None
    upside_pct: float | None = None


class ReverseDcfResult(BaseModel):
    """Deterministic Reverse-DCF bisection output plus 5x5 sensitivity grid."""

    applicable: bool = True
    reason_if_inapplicable: str | None = None
    base_fcf_used: float | None = None
    fcf_basis: Literal["sbc_adjusted_fcf", "free_cash_flow", "none"] = "none"
    implied_fcf_growth_5y: float | None = None
    converged: bool = False
    historical_fcf_cagr_3y: float | None = None
    expectations_gap: float | None = None
    sensitivity_grid: list[SensitivityCell] = Field(default_factory=list)


class HorizonScenario(BaseModel):
    """Probability-weighted scenario valuation for one horizon (12m, 3y, or 5y)."""

    horizon: Literal["12m", "3y", "5y"]
    years: float
    bear_price: float | None = None
    base_price: float | None = None
    bull_price: float | None = None
    expected_price: float | None = None
    expected_total_return: float | None = None
    expected_cagr: float | None = None
    bear_prob: float = 0.25
    base_prob: float = 0.50
    bull_prob: float = 0.25


class MonteCarloDistribution(BaseModel):
    """Seeded deterministic Monte Carlo fair-value distribution."""

    applicable: bool = False
    runs: int = 0
    p10_price: float | None = None
    p25_price: float | None = None
    p50_price: float | None = None
    p75_price: float | None = None
    p90_price: float | None = None
    prob_above_current_price: float | None = None
    prob_above_hurdle_cagr: float | None = None


class ValuationReport(BaseModel):
    """Comprehensive sector-aware deterministic valuation output."""

    ticker: str
    primary_methodology: str
    applicable: bool = True
    current_price: float | None = None
    assumptions: ValuationAssumptions
    # Fair-value ranges (deliberately avoids false point-estimate precision)
    fair_value_low: float | None = None
    fair_value_base: float | None = None
    fair_value_high: float | None = None
    margin_of_safety_base: float | None = None
    liquidation_floor_per_share: float | None = None
    # Method-specific outputs
    dcf_fair_value_per_share: float | None = None
    residual_income_per_share: float | None = None
    ffo_multiple_per_share: float | None = None
    normalized_ebit_multiple_per_share: float | None = None
    reverse_dcf: ReverseDcfResult = Field(default_factory=ReverseDcfResult)
    scenarios: list[HorizonScenario] = Field(default_factory=list)
    monte_carlo: MonteCarloDistribution = Field(default_factory=MonteCarloDistribution)
    # Explicit 3-way distinction: business quality vs price vs opportunity
    business_quality_tier: Literal["high", "moderate", "weak", "insufficient_data"] = (
        "insufficient_data"
    )
    valuation_tier: Literal["undervalued", "fairly_valued", "expensive", "insufficient_data"] = (
        "insufficient_data"
    )
    reinvestment_sanity_notes: list[str] = Field(default_factory=list)
    uncertainty_band: Literal["narrow", "moderate", "wide", "extreme"] = "wide"


def _enterprise_value_from_fcf(
    base_fcf: float,
    growth_rate: float,
    discount_rate: float,
    terminal_multiple: float,
    years: int,
) -> float:
    """Compute PV of projected FCFs plus terminal exit multiple EV."""
    pv = 0.0
    fcf = base_fcf
    for yr in range(1, years + 1):
        fcf *= 1.0 + growth_rate
        pv += fcf / ((1.0 + discount_rate) ** yr)
    terminal_value = fcf * terminal_multiple
    pv += terminal_value / ((1.0 + discount_rate) ** years)
    return pv


def solve_reverse_dcf_growth(
    base_fcf: float,
    target_ev: float,
    discount_rate: float,
    terminal_multiple: float,
    years: int = 5,
    low_bound: float = -0.35,
    high_bound: float = 0.65,
    tol: float = 1e-6,
    max_iter: int = 80,
) -> tuple[float | None, bool]:
    """Deterministically bisect implied annual FCF growth rate matching target EV."""
    if base_fcf <= 0 or target_ev <= 0 or discount_rate <= 0 or terminal_multiple <= 0:
        return None, False
    f_low = (
        _enterprise_value_from_fcf(base_fcf, low_bound, discount_rate, terminal_multiple, years)
        - target_ev
    )
    f_high = (
        _enterprise_value_from_fcf(base_fcf, high_bound, discount_rate, terminal_multiple, years)
        - target_ev
    )
    if f_low > 0:
        return low_bound, False
    if f_high < 0:
        return high_bound, False
    lo, hi = low_bound, high_bound
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        f_mid = (
            _enterprise_value_from_fcf(base_fcf, mid, discount_rate, terminal_multiple, years)
            - target_ev
        )
        if abs(f_mid) / target_ev < tol or (hi - lo) < 1e-7:
            return round(mid, 6), True
        if f_mid < 0:
            lo = mid
        else:
            hi = mid
    return round(0.5 * (lo + hi), 6), True


def _select_base_fcf(
    quant: QuantMetricsReport, use_sbc_adjusted: bool
) -> tuple[float | None, Literal["sbc_adjusted_fcf", "free_cash_flow", "none"]]:
    if use_sbc_adjusted and quant.sbc_adjusted_fcf is not None:
        return quant.sbc_adjusted_fcf, "sbc_adjusted_fcf"
    if quant.free_cash_flow is not None:
        return quant.free_cash_flow, "free_cash_flow"
    return None, "none"


def _estimate_sustainable_growth(
    quant: QuantMetricsReport,
) -> tuple[float, list[str]]:
    """Estimate bounded base growth anchored to historical CAGR and ROIC reinvestment."""
    notes: list[str] = []
    candidates: list[float] = []
    for val in (quant.revenue_cagr_3y, quant.operating_income_cagr_3y, quant.fcf_cagr_3y):
        if val is not None and math.isfinite(val):
            candidates.append(max(-0.12, min(val, 0.25)))
    hist_anchor = sum(candidates) / len(candidates) if candidates else 0.04
    # Apply mean-reversion shrinkage toward long-run nominal GDP (~4.5%)
    shrunk_growth = 0.65 * hist_anchor + 0.35 * 0.045

    if quant.roic is not None and quant.roic > 0:
        # Growth cap from reinvestment economics (max 70% reinvestment * ROIC)
        reinvest_cap = min(0.22, max(0.02, 0.70 * quant.roic))
        if shrunk_growth > reinvest_cap:
            notes.append(
                f"Capped base growth from {shrunk_growth:.1%} to {reinvest_cap:.1%} "
                f"based on ROIC ({quant.roic:.1%}) reinvestment capacity."
            )
            shrunk_growth = reinvest_cap
    elif quant.roic is not None and quant.roic <= 0:
        notes.append("Non-positive ROIC limits value-accretive reinvestment growth.")
        shrunk_growth = min(shrunk_growth, 0.0)

    return max(-0.10, min(shrunk_growth, 0.20)), notes


def _compute_liquidation_floor_per_share(quant: QuantMetricsReport) -> float | None:
    """Conservative tangible recovery floor per diluted share."""
    shares = quant.shares_diluted
    if shares is None or shares <= 0 or not quant.yearly_history:
        return None
    latest = quant.yearly_history[-1]
    if latest.total_assets is None or latest.total_liabilities is None:
        return None
    cash = latest.cash_total or 0.0
    other_assets = max(0.0, latest.total_assets - cash)
    recoverable_assets = cash + 0.45 * other_assets
    net_recovery = max(0.0, recoverable_assets - latest.total_liabilities)
    return round(net_recovery / shares, 2)


def _compute_residual_income_per_share(
    quant: QuantMetricsReport,
    assumptions: ValuationAssumptions,
) -> float | None:
    """Excess-return / residual-income model suited for banks and insurers."""
    eq = quant.shareholders_equity
    roe = quant.roe
    shares = quant.shares_diluted
    if eq is None or eq <= 0 or roe is None or shares is None or shares <= 0:
        return None
    coe = max(0.075, assumptions.risk_free_rate + 1.05 * assumptions.equity_risk_premium)
    # Mean-revert ROE modestly toward 11% over projection horizon
    pv_excess = 0.0
    book = eq
    retention = 0.45
    for yr in range(1, assumptions.projection_years + 1):
        fade = yr / assumptions.projection_years
        proj_roe = roe * (1.0 - 0.30 * fade) + 0.11 * (0.30 * fade)
        excess_return = (proj_roe - coe) * book
        pv_excess += excess_return / ((1.0 + coe) ** yr)
        book *= 1.0 + max(-0.05, min(0.12, proj_roe * retention))
    terminal_roe = 0.65 * roe + 0.35 * 0.11
    terminal_excess = (terminal_roe - coe) * book / max(coe - 0.025, 0.03)
    # Haircut perpetual excess returns by 50% for competitive fade
    pv_excess += (0.50 * terminal_excess) / ((1.0 + coe) ** assumptions.projection_years)
    equity_value = max(0.0, eq + pv_excess)
    return round(equity_value / shares, 2)


def _compute_reit_ffo_per_share(
    quant: QuantMetricsReport,
    assumptions: ValuationAssumptions,
) -> float | None:
    """REIT P/FFO valuation anchored to interest-rate spread."""
    ffo = quant.ffo
    shares = quant.shares_diluted
    if ffo is None or ffo <= 0 or shares is None or shares <= 0:
        return None
    # Target AFFO/FFO cap rate scales with 10Y risk-free rate
    target_yield = max(0.045, assumptions.risk_free_rate + 0.025)
    target_multiple = min(24.0, max(9.0, 1.0 / target_yield))
    return round((ffo * target_multiple) / shares, 2)


def _classify_business_quality(
    quant: QuantMetricsReport,
) -> Literal["high", "moderate", "weak", "insufficient_data"]:
    if quant.reporting_basis == "INSUFFICIENT" or quant.data_completeness < 0.6:
        return "insufficient_data"
    score = 0
    if quant.business_model in FINANCIAL_MODELS:
        if quant.roe is not None and quant.roe >= 0.12:
            score += 2
        elif quant.roe is not None and quant.roe >= 0.08:
            score += 1
    else:
        if quant.roic is not None and quant.roic >= 0.15:
            score += 2
        elif quant.roic is not None and quant.roic >= 0.08:
            score += 1
    if quant.operating_margin is not None and quant.operating_margin >= 0.15:
        score += 1
    if quant.forensics.piotroski_f_score is not None and quant.forensics.piotroski_f_score >= 6:
        score += 1
    if quant.consecutive_negative_fcf_years == 0:
        score += 1
    if quant.revenue_cagr_3y is not None and quant.revenue_cagr_3y < -0.03:
        score -= 2
    if score >= 4:
        return "high"
    if score >= 2:
        return "moderate"
    return "weak"


def compute_valuation(
    quant: QuantMetricsReport,
    assumptions: ValuationAssumptions | None = None,
) -> ValuationReport:
    """Run sector-aware valuation, Reverse-DCF, sensitivity grid, scenarios, and Monte Carlo."""
    cfg = assumptions or ValuationAssumptions()
    price = quant.current_price
    shares = quant.shares_diluted
    net_debt = quant.net_debt or 0.0
    quality_tier = _classify_business_quality(quant)

    if price is None or price <= 0 or shares is None or shares <= 0:
        return ValuationReport(
            ticker=quant.ticker,
            primary_methodology="insufficient_data",
            applicable=False,
            current_price=price,
            assumptions=cfg,
            business_quality_tier=quality_tier,
            valuation_tier="insufficient_data",
            uncertainty_band="extreme",
            reverse_dcf=ReverseDcfResult(
                applicable=False,
                reason_if_inapplicable="Missing valid current price or diluted shares.",
            ),
        )

    base_growth, sanity_notes = _estimate_sustainable_growth(quant)
    base_fcf, fcf_basis = _select_base_fcf(quant, cfg.use_sbc_adjusted_fcf)
    liquidation_floor = _compute_liquidation_floor_per_share(quant)

    # 1. Reverse-DCF & 5x5 Sensitivity Grid
    rev_dcf = ReverseDcfResult(base_fcf_used=base_fcf, fcf_basis=fcf_basis)
    dcf_fair_value: float | None = None
    if (
        quant.business_model not in FINANCIAL_MODELS
        and base_fcf is not None
        and base_fcf > 0
        and quant.enterprise_value is not None
        and quant.enterprise_value > 0
    ):
        implied_g, converged = solve_reverse_dcf_growth(
            base_fcf=base_fcf,
            target_ev=quant.enterprise_value,
            discount_rate=cfg.discount_rate,
            terminal_multiple=cfg.terminal_multiple,
            years=cfg.projection_years,
        )
        fair_ev = _enterprise_value_from_fcf(
            base_fcf,
            base_growth,
            cfg.discount_rate,
            cfg.terminal_multiple,
            cfg.projection_years,
        )
        fair_eq = max(0.0, fair_ev - net_debt)
        dcf_fair_value = round(fair_eq / shares, 2)

        discount_steps = [round(cfg.discount_rate + d, 4) for d in (-0.02, -0.01, 0.0, 0.01, 0.02)]
        mult_steps = [
            round(max(4.0, cfg.terminal_multiple + m), 2) for m in (-4.0, -2.0, 0.0, 2.0, 4.0)
        ]
        grid: list[SensitivityCell] = []
        for r in discount_steps:
            if r <= 0.02:
                continue
            for m in mult_steps:
                cell_g, _ = solve_reverse_dcf_growth(
                    base_fcf=base_fcf,
                    target_ev=quant.enterprise_value,
                    discount_rate=r,
                    terminal_multiple=m,
                    years=cfg.projection_years,
                )
                cell_ev = _enterprise_value_from_fcf(
                    base_fcf, base_growth, r, m, cfg.projection_years
                )
                cell_px = round(max(0.0, cell_ev - net_debt) / shares, 2)
                grid.append(
                    SensitivityCell(
                        discount_rate=r,
                        terminal_multiple=m,
                        implied_fcf_growth=cell_g,
                        fair_value_per_share=cell_px,
                        upside_pct=round((cell_px / price) - 1.0, 4),
                    )
                )
        gap = (
            round(implied_g - quant.fcf_cagr_3y, 4)
            if (implied_g is not None and quant.fcf_cagr_3y is not None)
            else None
        )
        rev_dcf = ReverseDcfResult(
            applicable=True,
            base_fcf_used=base_fcf,
            fcf_basis=fcf_basis,
            implied_fcf_growth_5y=implied_g,
            converged=converged,
            historical_fcf_cagr_3y=quant.fcf_cagr_3y,
            expectations_gap=gap,
            sensitivity_grid=grid,
        )
    else:
        reason = (
            "Reverse-DCF on FCF is not applicable to bank/insurance balance sheets."
            if quant.business_model in FINANCIAL_MODELS
            else "Non-positive or missing free cash flow precludes standard FCF Reverse-DCF."
        )
        rev_dcf = ReverseDcfResult(
            applicable=False,
            reason_if_inapplicable=reason,
            base_fcf_used=base_fcf,
            fcf_basis=fcf_basis,
        )

    # 2. Sector-specific secondary models
    ri_value = _compute_residual_income_per_share(quant, cfg)
    ffo_value = _compute_reit_ffo_per_share(quant, cfg) if quant.business_model == "reit" else None
    norm_ebit_value: float | None = None
    if (
        quant.business_model not in FINANCIAL_MODELS
        and quant.operating_income is not None
        and quant.operating_income > 0
    ):
        target_ev_ebit = min(22.0, max(8.0, 10.0 + 40.0 * max(0.0, base_growth)))
        ev_est = quant.operating_income * target_ev_ebit
        norm_ebit_value = round(max(0.0, ev_est - net_debt) / shares, 2)

    # 3. Select primary fair value based on business model
    if quant.business_model in FINANCIAL_MODELS and ri_value is not None:
        primary_method = "residual_income_excess_return"
        fv_base = ri_value
    elif quant.business_model == "reit" and ffo_value is not None:
        primary_method = "reit_ffo_cap_rate"
        fv_base = ffo_value
    elif quant.business_model == "distressed" or (
        dcf_fair_value is None and norm_ebit_value is None
    ):
        primary_method = "liquidation_recovery_floor"
        fv_base = liquidation_floor
    elif dcf_fair_value is not None and norm_ebit_value is not None:
        primary_method = (
            "sbc_adjusted_dcf_and_ebit_blend"
            if quant.business_model == "software"
            else "dcf_and_normalized_ebit_blend"
        )
        fv_base = round(0.65 * dcf_fair_value + 0.35 * norm_ebit_value, 2)
    elif dcf_fair_value is not None:
        primary_method = "forward_dcf"
        fv_base = dcf_fair_value
    else:
        primary_method = "normalized_ebit_multiple"
        fv_base = norm_ebit_value

    if fv_base is None or fv_base <= 0:
        fv_low = liquidation_floor or 0.0
        fv_high = max(fv_low, price * 0.5)
        return ValuationReport(
            ticker=quant.ticker,
            primary_methodology=primary_method,
            applicable=False,
            current_price=price,
            assumptions=cfg,
            fair_value_low=round(fv_low, 2),
            fair_value_base=round(fv_low, 2),
            fair_value_high=round(fv_high, 2),
            margin_of_safety_base=round((fv_low - price) / price, 4),
            liquidation_floor_per_share=liquidation_floor,
            dcf_fair_value_per_share=dcf_fair_value,
            residual_income_per_share=ri_value,
            ffo_multiple_per_share=ffo_value,
            normalized_ebit_multiple_per_share=norm_ebit_value,
            reverse_dcf=rev_dcf,
            business_quality_tier=quality_tier,
            valuation_tier="expensive",
            reinvestment_sanity_notes=sanity_notes,
            uncertainty_band="extreme",
        )

    spread = 0.18 if quality_tier == "high" else (0.25 if quality_tier == "moderate" else 0.35)
    fv_low = round(max(liquidation_floor or 0.0, fv_base * (1.0 - spread)), 2)
    fv_high = round(fv_base * (1.0 + spread), 2)
    mos = round((fv_base - price) / fv_base, 4)

    if mos >= 0.15:
        val_tier: Literal["undervalued", "fairly_valued", "expensive", "insufficient_data"] = (
            "undervalued"
        )
    elif mos <= -0.15:
        val_tier = "expensive"
    else:
        val_tier = "fairly_valued"

    # 4. Multi-horizon probability-weighted scenarios (12m, 3y, 5y)
    # Price converges toward intrinsic value over ~3y while intrinsic value compounds at growth
    scenarios: list[HorizonScenario] = []
    bear_g = max(-0.12, base_growth - 0.05)
    bull_g = min(0.24, base_growth + 0.04)
    for label, yrs, conv in (("12m", 1.0, 0.45), ("3y", 3.0, 0.85), ("5y", 5.0, 1.0)):
        target_bear = fv_low * ((1.0 + bear_g) ** yrs)
        target_base = fv_base * ((1.0 + base_growth) ** yrs)
        target_bull = fv_high * ((1.0 + bull_g) ** yrs)
        p_bear = round(max(0.01, price + conv * (target_bear - price)), 2)
        p_base = round(max(0.01, price + conv * (target_base - price)), 2)
        p_bull = round(max(0.01, price + conv * (target_bull - price)), 2)
        expected_px = round(0.25 * p_bear + 0.50 * p_base + 0.25 * p_bull, 2)
        tot_ret = round((expected_px / price) - 1.0, 4)
        exp_cagr = round((expected_px / price) ** (1.0 / yrs) - 1.0, 4)
        scenarios.append(
            HorizonScenario(
                horizon=label,  # type: ignore[arg-type]
                years=yrs,
                bear_price=p_bear,
                base_price=p_base,
                bull_price=p_bull,
                expected_price=expected_px,
                expected_total_return=tot_ret,
                expected_cagr=exp_cagr,
            )
        )

    # 5. Seeded deterministic Monte Carlo around DCF or primary valuation
    rng = random.Random(cfg.random_seed)
    draws: list[float] = []
    for _ in range(cfg.monte_carlo_runs):
        if base_fcf is not None and base_fcf > 0 and quant.business_model not in FINANCIAL_MODELS:
            g_draw = max(-0.15, min(0.30, rng.gauss(base_growth, 0.045)))
            r_draw = max(0.06, min(0.20, rng.gauss(cfg.discount_rate, 0.012)))
            m_draw = max(6.0, min(35.0, rng.gauss(cfg.terminal_multiple, 2.5)))
            ev_draw = _enterprise_value_from_fcf(
                base_fcf, g_draw, r_draw, m_draw, cfg.projection_years
            )
            px_draw = max(0.0, (ev_draw - net_debt) / shares)
        else:
            px_draw = max(0.0, rng.gauss(fv_base, fv_base * (spread * 0.75)))
        draws.append(px_draw)
    draws.sort()

    def _pct(p: float) -> float:
        idx = min(len(draws) - 1, max(0, int(round(p * (len(draws) - 1)))))
        return round(draws[idx], 2)

    hurdle_price = price * (
        (1.0 + cfg.discount_rate) ** 3.0 / ((1.0 + max(0.0, base_growth)) ** 3.0)
    )
    mc = MonteCarloDistribution(
        applicable=True,
        runs=len(draws),
        p10_price=_pct(0.10),
        p25_price=_pct(0.25),
        p50_price=_pct(0.50),
        p75_price=_pct(0.75),
        p90_price=_pct(0.90),
        prob_above_current_price=round(sum(1 for d in draws if d > price) / len(draws), 4),
        prob_above_hurdle_cagr=round(sum(1 for d in draws if d > hurdle_price) / len(draws), 4),
    )

    iqr_ratio = ((mc.p75_price or fv_high) - (mc.p25_price or fv_low)) / max(fv_base, 1.0)
    if iqr_ratio <= 0.28 and quality_tier == "high":
        unc_band: Literal["narrow", "moderate", "wide", "extreme"] = "narrow"
    elif iqr_ratio <= 0.45:
        unc_band = "moderate"
    elif iqr_ratio <= 0.75:
        unc_band = "wide"
    else:
        unc_band = "extreme"

    return ValuationReport(
        ticker=quant.ticker,
        primary_methodology=primary_method,
        applicable=True,
        current_price=price,
        assumptions=cfg,
        fair_value_low=fv_low,
        fair_value_base=fv_base,
        fair_value_high=fv_high,
        margin_of_safety_base=mos,
        liquidation_floor_per_share=liquidation_floor,
        dcf_fair_value_per_share=dcf_fair_value,
        residual_income_per_share=ri_value,
        ffo_multiple_per_share=ffo_value,
        normalized_ebit_multiple_per_share=norm_ebit_value,
        reverse_dcf=rev_dcf,
        scenarios=scenarios,
        monte_carlo=mc,
        business_quality_tier=quality_tier,
        valuation_tier=val_tier,
        reinvestment_sanity_notes=sanity_notes,
        uncertainty_band=unc_band,
    )
