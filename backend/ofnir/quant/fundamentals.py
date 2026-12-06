"""Pure-Python deterministic accounting quality, forensic, and price-momentum engine."""

from __future__ import annotations

import math
from collections import defaultdict
from statistics import stdev
from typing import Any, Literal

from pydantic import BaseModel, Field

from ofnir.storage.models import (
    BusinessModelType,
    FinancialFact,
    InsiderTransaction,
    PriceBar,
)

FINANCIAL_MODELS: set[BusinessModelType] = {"bank", "insurance"}


def _safe_div(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator is None or abs(denominator) < 1e-12:
        return None
    result = numerator / denominator
    return result if math.isfinite(result) else None


def _cagr(start_val: float | None, end_val: float | None, years: int) -> float | None:
    if start_val is None or end_val is None or years <= 0:
        return None
    if start_val <= 0 or end_val <= 0:
        return None
    val = (end_val / start_val) ** (1.0 / years) - 1.0
    return val if math.isfinite(val) else None


def _resolve_pit_facts(
    facts: list[FinancialFact],
    as_of_date: str | None = None,
) -> dict[tuple[int, str], dict[str, FinancialFact]]:
    """Deduplicate facts to latest filed value per (fiscal_year, fiscal_period, metric) <= as_of."""
    ordered = sorted(
        facts,
        key=lambda f: (f.fiscal_year, f.fiscal_period, f.filed_at, f.accession_no),
    )
    by_period: dict[tuple[int, str], dict[str, FinancialFact]] = defaultdict(dict)
    for fact in ordered:
        if as_of_date is not None and fact.filed_at > as_of_date:
            continue
        by_period[(fact.fiscal_year, fact.fiscal_period)][fact.metric] = fact
    return dict(by_period)


class YearlyFinancialSnapshot(BaseModel):
    """Normalized annual financial snapshot for charts, trends, and deterministic math."""

    fiscal_year: int
    period_end: str
    filed_at: str
    revenue: float | None = None
    gross_profit: float | None = None
    operating_income: float | None = None
    net_income: float | None = None
    operating_cash_flow: float | None = None
    capex: float | None = None
    free_cash_flow: float | None = None
    sbc_adjusted_fcf: float | None = None
    ebitda: float | None = None
    stock_based_comp: float | None = None
    interest_expense: float | None = None
    total_debt: float | None = None
    cash_total: float | None = None
    net_debt: float | None = None
    total_assets: float | None = None
    total_liabilities: float | None = None
    shareholders_equity: float | None = None
    shares_diluted: float | None = None
    roic: float | None = None
    roe: float | None = None
    gross_margin: float | None = None
    operating_margin: float | None = None
    fcf_margin: float | None = None


class ForensicScores(BaseModel):
    """Deterministic accounting quality and distress indicators."""

    piotroski_f_score: int | None = None
    piotroski_available_components: int = 0
    altman_z_score: float | None = None
    altman_zone: Literal["safe", "grey", "distress", "not_applicable"] = "not_applicable"
    beneish_m_score: float | None = None
    beneish_manipulation_flag: bool = False
    sloan_accruals_ratio: float | None = None
    fcf_to_net_income: float | None = None
    ocf_to_net_income: float | None = None


class PriceMomentumMetrics(BaseModel):
    """Deterministic total-return momentum, volatility, drawdown, and liquidity metrics."""

    latest_price: float | None = None
    latest_trade_date: str | None = None
    price_source: str = "none"
    bars_count: int = 0
    momentum_12_1m: float | None = None
    momentum_6m: float | None = None
    momentum_1m: float | None = None
    annualized_volatility: float | None = None
    max_drawdown_1y: float | None = None
    price_vs_200d_sma: float | None = None
    avg_daily_dollar_volume_20d: float | None = None


class InsiderActivitySummary(BaseModel):
    """Deterministic summary of SEC Form 4 open-market insider buying/selling."""

    open_market_buy_count: int = 0
    open_market_sell_count: int = 0
    net_insider_shares: float = 0.0
    net_insider_value_usd: float = 0.0
    distinct_officer_buyers: int = 0


class QuantMetricsReport(BaseModel):
    """Complete deterministic fundamental, quality, forensic, and market report."""

    ticker: str
    as_of_date: str | None = None
    business_model: BusinessModelType = "operating"
    reporting_basis: Literal["TTM", "FY", "INSUFFICIENT"] = "INSUFFICIENT"
    latest_fiscal_year: int | None = None
    latest_period_end: str | None = None
    latest_filed_at: str | None = None
    # Scale & enterprise value
    current_price: float | None = None
    shares_diluted: float | None = None
    common_shares_outstanding: float | None = None
    market_cap: float | None = None
    total_debt: float | None = None
    cash_total: float | None = None
    net_debt: float | None = None
    enterprise_value: float | None = None
    # Core flows (latest FY or TTM)
    revenue: float | None = None
    gross_profit: float | None = None
    operating_income: float | None = None
    net_income: float | None = None
    operating_cash_flow: float | None = None
    capex: float | None = None
    free_cash_flow: float | None = None
    sbc_adjusted_fcf: float | None = None
    ebitda: float | None = None
    ffo: float | None = None
    stock_based_comp: float | None = None
    interest_expense: float | None = None
    shareholders_equity: float | None = None
    total_assets: float | None = None
    # Growth & profitability
    revenue_growth_1y: float | None = None
    revenue_cagr_3y: float | None = None
    revenue_cagr_5y: float | None = None
    operating_income_cagr_3y: float | None = None
    fcf_cagr_3y: float | None = None
    gross_margin: float | None = None
    operating_margin: float | None = None
    net_margin: float | None = None
    fcf_margin: float | None = None
    operating_margin_delta_3y: float | None = None
    roic: float | None = None
    incremental_roic_3y: float | None = None
    roe: float | None = None
    roa: float | None = None
    gross_profitability: float | None = None
    # Solvency & capital allocation
    interest_coverage: float | None = None
    net_debt_to_ebitda: float | None = None
    debt_to_equity: float | None = None
    equity_to_assets: float | None = None
    current_ratio: float | None = None
    share_dilution_1y: float | None = None
    share_dilution_3y_cagr: float | None = None
    sbc_to_revenue: float | None = None
    sbc_to_fcf: float | None = None
    shareholder_yield: float | None = None
    consecutive_negative_fcf_years: int = 0
    # Multiples
    fcf_yield: float | None = None
    sbc_adj_fcf_yield: float | None = None
    earnings_yield: float | None = None
    ev_to_ebit: float | None = None
    ev_to_ebitda: float | None = None
    pe_ratio: float | None = None
    pb_ratio: float | None = None
    ev_to_sales: float | None = None
    price_to_ffo: float | None = None
    # Composite sub-reports
    forensics: ForensicScores = Field(default_factory=ForensicScores)
    momentum: PriceMomentumMetrics = Field(default_factory=PriceMomentumMetrics)
    insider_activity: InsiderActivitySummary = Field(default_factory=InsiderActivitySummary)
    yearly_history: list[YearlyFinancialSnapshot] = Field(default_factory=list)
    missing_metrics: list[str] = Field(default_factory=list)
    data_completeness: float = 0.0


def compute_price_momentum(
    price_bars: list[PriceBar],
    spot_price: float | None = None,
    spot_date: str | None = None,
    as_of_date: str | None = None,
) -> PriceMomentumMetrics:
    """Compute total-return momentum, volatility, drawdown, and liquidity from adj_close."""
    filtered = [bar for bar in price_bars if as_of_date is None or bar.trade_date <= as_of_date]
    filtered.sort(key=lambda b: b.trade_date)

    if not filtered:
        if (
            spot_price is not None
            and spot_price > 0
            and (as_of_date is None or spot_date is None or spot_date <= as_of_date)
        ):
            return PriceMomentumMetrics(
                latest_price=spot_price,
                latest_trade_date=spot_date,
                price_source="spot_quote",
                bars_count=0,
            )
        return PriceMomentumMetrics()

    adj_closes = [bar.adj_close for bar in filtered]
    n = len(adj_closes)
    latest_bar = filtered[-1]
    use_spot = (
        spot_price is not None
        and spot_price > 0
        and (as_of_date is None or (spot_date is not None and spot_date <= as_of_date))
        and (spot_date is None or spot_date >= latest_bar.trade_date)
    )
    latest_price = spot_price if use_spot and spot_price is not None else latest_bar.close
    latest_date = spot_date if use_spot and spot_date is not None else latest_bar.trade_date
    source = "spot_quote" if use_spot else "price_bars"

    mom_1m = (adj_closes[-1] / adj_closes[-22] - 1.0) if n >= 22 else None
    mom_6m = (adj_closes[-1] / adj_closes[-127] - 1.0) if n >= 127 else None
    mom_12_1m = (adj_closes[-22] / adj_closes[-252] - 1.0) if n >= 252 else None

    daily_returns = [
        adj_closes[idx] / adj_closes[idx - 1] - 1.0
        for idx in range(1, n)
        if adj_closes[idx - 1] > 0
    ]
    ann_vol = stdev(daily_returns) * math.sqrt(252.0) if len(daily_returns) >= 20 else None

    window_1y = adj_closes[-252:] if n >= 2 else adj_closes
    peak = window_1y[0]
    max_dd = 0.0
    for px in window_1y:
        if px > peak:
            peak = px
        dd = (px / peak) - 1.0 if peak > 0 else 0.0
        if dd < max_dd:
            max_dd = dd

    sma_200 = sum(adj_closes[-200:]) / 200.0 if n >= 200 else None
    price_vs_sma200 = (adj_closes[-1] / sma_200 - 1.0) if sma_200 and sma_200 > 0 else None

    recent_20 = filtered[-20:]
    dollar_vols = [bar.close * bar.volume for bar in recent_20]
    avg_dollar_vol = sum(dollar_vols) / len(dollar_vols) if dollar_vols else None

    return PriceMomentumMetrics(
        latest_price=latest_price,
        latest_trade_date=latest_date,
        price_source=source,
        bars_count=n,
        momentum_12_1m=mom_12_1m,
        momentum_6m=mom_6m,
        momentum_1m=mom_1m,
        annualized_volatility=ann_vol,
        max_drawdown_1y=max_dd if n >= 2 else None,
        price_vs_200d_sma=price_vs_sma200,
        avg_daily_dollar_volume_20d=avg_dollar_vol,
    )


def summarize_insider_activity(
    transactions: list[InsiderTransaction],
    as_of_date: str | None = None,
) -> InsiderActivitySummary:
    """Summarize Form 4 open-market purchases (P) and sales (S) up to as_of_date."""
    buys = 0
    sells = 0
    net_shares = 0.0
    net_value = 0.0
    officer_buyers: set[str] = set()
    for txn in transactions:
        if as_of_date is not None and txn.filed_at > as_of_date:
            continue
        code = txn.transaction_code.strip().upper()
        if code == "P":
            buys += 1
            qty = abs(txn.shares)
            net_shares += qty
            if txn.price_per_share is not None:
                net_value += qty * txn.price_per_share
            if txn.is_officer or txn.is_director:
                officer_buyers.add(txn.insider_name.strip().lower())
        elif code == "S":
            sells += 1
            qty = abs(txn.shares)
            net_shares -= qty
            if txn.price_per_share is not None:
                net_value -= qty * txn.price_per_share
    return InsiderActivitySummary(
        open_market_buy_count=buys,
        open_market_sell_count=sells,
        net_insider_shares=net_shares,
        net_insider_value_usd=net_value,
        distinct_officer_buyers=len(officer_buyers),
    )


def _resolve_cash_total(metrics: dict[str, float]) -> float | None:
    if "cash_and_short_term_investments" in metrics:
        return metrics["cash_and_short_term_investments"]
    cash = metrics.get("cash_and_equivalents")
    sti = metrics.get("short_term_investments")
    if cash is not None and sti is not None:
        return cash + sti
    return cash


def _resolve_total_debt(metrics: dict[str, float]) -> float | None:
    if "total_debt" in metrics:
        return metrics["total_debt"]
    components = [
        metrics.get("short_term_debt"),
        metrics.get("long_term_debt"),
        metrics.get("lease_liabilities"),
    ]
    present = [c for c in components if c is not None]
    return sum(present) if present else None


def _resolve_gross_profit(metrics: dict[str, float]) -> float | None:
    if "gross_profit" in metrics:
        return metrics["gross_profit"]
    rev = metrics.get("revenue")
    cogs = metrics.get("cost_of_revenue")
    if rev is not None and cogs is not None:
        return rev - cogs
    return None


def _effective_tax_rate(metrics: dict[str, float]) -> float:
    pretax = metrics.get("pretax_income")
    tax = metrics.get("income_tax_expense")
    if pretax is not None and tax is not None and pretax > 0:
        rate = tax / pretax
        if math.isfinite(rate):
            return min(max(rate, 0.12), 0.32)
    return 0.21


def _compute_roic(metrics: dict[str, float]) -> tuple[float | None, float | None, float | None]:
    """Return (roic, nopat, invested_capital) using deterministic NOPAT / IC."""
    ebit = metrics.get("operating_income")
    equity = metrics.get("shareholders_equity")
    debt = _resolve_total_debt(metrics)
    cash = _resolve_cash_total(metrics) or 0.0
    if ebit is None or equity is None:
        return None, None, None
    tax_rate = _effective_tax_rate(metrics)
    nopat = ebit * (1.0 - tax_rate)
    total_debt = debt if debt is not None else 0.0
    # Subtract excess cash while keeping a 2% operating-cash floor so net-cash firms stay well-posed
    rev = metrics.get("revenue") or 0.0
    excess_cash = max(0.0, cash - 0.02 * max(rev, 0.0))
    invested_capital = equity + total_debt - excess_cash
    if invested_capital <= 0:
        invested_capital = equity + total_debt
    if invested_capital <= 0:
        return None, nopat, None
    return _safe_div(nopat, invested_capital), nopat, invested_capital


def _compute_piotroski(
    curr: dict[str, float],
    prev: dict[str, float] | None,
) -> tuple[int | None, int]:
    score = 0
    avail = 0

    ni = curr.get("net_income")
    assets = curr.get("total_assets")
    ocf = curr.get("operating_cash_flow")
    roa = _safe_div(ni, assets)
    if roa is not None:
        avail += 1
        if roa > 0:
            score += 1
    if ocf is not None:
        avail += 1
        if ocf > 0:
            score += 1
    if ocf is not None and ni is not None:
        avail += 1
        if ocf > ni:
            score += 1

    if prev is not None:
        prev_roa = _safe_div(prev.get("net_income"), prev.get("total_assets"))
        if roa is not None and prev_roa is not None:
            avail += 1
            if roa > prev_roa:
                score += 1

        curr_lev = _safe_div(curr.get("long_term_debt") or _resolve_total_debt(curr), assets)
        prev_lev = _safe_div(
            prev.get("long_term_debt") or _resolve_total_debt(prev), prev.get("total_assets")
        )
        if curr_lev is not None and prev_lev is not None:
            avail += 1
            if curr_lev <= prev_lev + 1e-9:
                score += 1

        curr_cr = _safe_div(curr.get("current_assets"), curr.get("current_liabilities"))
        prev_cr = _safe_div(prev.get("current_assets"), prev.get("current_liabilities"))
        if curr_cr is not None and prev_cr is not None:
            avail += 1
            if curr_cr > prev_cr:
                score += 1

        curr_sh = curr.get("shares_diluted") or curr.get("common_shares_outstanding")
        prev_sh = prev.get("shares_diluted") or prev.get("common_shares_outstanding")
        if curr_sh is not None and prev_sh is not None:
            avail += 1
            if curr_sh <= prev_sh * 1.005:
                score += 1

        curr_gm = _safe_div(_resolve_gross_profit(curr), curr.get("revenue"))
        prev_gm = _safe_div(_resolve_gross_profit(prev), prev.get("revenue"))
        if curr_gm is not None and prev_gm is not None:
            avail += 1
            if curr_gm > prev_gm:
                score += 1

        curr_at = _safe_div(curr.get("revenue"), assets)
        prev_at = _safe_div(prev.get("revenue"), prev.get("total_assets"))
        if curr_at is not None and prev_at is not None:
            avail += 1
            if curr_at > prev_at:
                score += 1

    return (score if avail >= 5 else None), avail


def _compute_altman_z(
    curr: dict[str, float],
    market_cap: float | None,
    business_model: BusinessModelType,
) -> tuple[float | None, Literal["safe", "grey", "distress", "not_applicable"]]:
    if business_model in FINANCIAL_MODELS or business_model == "reit":
        return None, "not_applicable"
    assets = curr.get("total_assets")
    liab = curr.get("total_liabilities")
    ca = curr.get("current_assets")
    cl = curr.get("current_liabilities")
    re = curr.get("retained_earnings")
    ebit = curr.get("operating_income")
    rev = curr.get("revenue")
    if (
        assets is None
        or assets <= 0
        or liab is None
        or liab <= 0
        or ca is None
        or cl is None
        or re is None
        or ebit is None
        or rev is None
        or market_cap is None
        or market_cap <= 0
    ):
        return None, "not_applicable"
    x1 = (ca - cl) / assets
    x2 = re / assets
    x3 = ebit / assets
    x4 = market_cap / liab
    x5 = rev / assets
    z = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5
    if not math.isfinite(z):
        return None, "not_applicable"
    if z > 2.99:
        return z, "safe"
    if z >= 1.81:
        return z, "grey"
    return z, "distress"


def _compute_beneish_m(
    curr: dict[str, float],
    prev: dict[str, float] | None,
    business_model: BusinessModelType,
) -> tuple[float | None, bool]:
    if prev is None or business_model in FINANCIAL_MODELS:
        return None, False
    rev_t, rev_p = curr.get("revenue"), prev.get("revenue")
    ar_t, ar_p = curr.get("accounts_receivable"), prev.get("accounts_receivable")
    gp_t, gp_p = _resolve_gross_profit(curr), _resolve_gross_profit(prev)
    assets_t, assets_p = curr.get("total_assets"), prev.get("total_assets")
    ca_t, ca_p = curr.get("current_assets"), prev.get("current_assets")
    ni_t, ocf_t = curr.get("net_income"), curr.get("operating_cash_flow")
    liab_t, liab_p = curr.get("total_liabilities"), prev.get("total_liabilities")
    if any(v is None or v <= 0 for v in (rev_t, rev_p, ar_t, ar_p, gp_t, gp_p, assets_t, assets_p)):
        return None, False
    assert rev_t and rev_p and ar_t and ar_p and gp_t and gp_p and assets_t and assets_p
    dsri = (ar_t / rev_t) / (ar_p / rev_p)
    gmi = (gp_p / rev_p) / max(gp_t / rev_t, 1e-6)
    sgi = rev_t / rev_p
    ppe_t = curr.get("property_plant_equipment") or 0.0
    ppe_p = prev.get("property_plant_equipment") or 0.0
    if ca_t is not None and ca_p is not None:
        aq_t = max(0.0, 1.0 - (ca_t + ppe_t) / assets_t)
        aq_p = max(1e-6, 1.0 - (ca_p + ppe_p) / assets_p)
        aqi = aq_t / aq_p
    else:
        aqi = 1.0
    depi = 1.0
    sgai = 1.0
    if liab_t is not None and liab_p is not None and liab_p > 0:
        lvgi = (liab_t / assets_t) / (liab_p / assets_p)
    else:
        lvgi = 1.0
    tata = ((ni_t - ocf_t) / assets_t) if (ni_t is not None and ocf_t is not None) else 0.0
    m_score = (
        -4.84
        + 0.92 * dsri
        + 0.528 * gmi
        + 0.404 * aqi
        + 0.892 * sgi
        + 0.115 * depi
        - 0.172 * sgai
        + 4.679 * tata
        - 0.327 * lvgi
    )
    if not math.isfinite(m_score):
        return None, False
    return m_score, m_score > -1.78


def compute_quant_metrics(
    ticker: str,
    facts: list[FinancialFact],
    price_bars: list[PriceBar],
    *,
    business_model: BusinessModelType = "operating",
    spot_price: float | None = None,
    spot_date: str | None = None,
    insider_transactions: list[InsiderTransaction] | None = None,
    as_of_date: str | None = None,
) -> QuantMetricsReport:
    """Compute complete deterministic fundamental, forensic, and market metrics."""
    normalized = ticker.strip().upper()
    momentum = compute_price_momentum(
        price_bars, spot_price=spot_price, spot_date=spot_date, as_of_date=as_of_date
    )
    insider_summary = summarize_insider_activity(insider_transactions or [], as_of_date=as_of_date)
    pit_periods = _resolve_pit_facts(facts, as_of_date=as_of_date)

    annual_years = sorted(fy for (fy, fp) in pit_periods if fp == "FY")
    if not annual_years:
        return QuantMetricsReport(
            ticker=normalized,
            as_of_date=as_of_date,
            business_model=business_model,
            reporting_basis="INSUFFICIENT",
            current_price=momentum.latest_price,
            momentum=momentum,
            insider_activity=insider_summary,
            missing_metrics=["annual_financial_statements"],
            data_completeness=0.0,
        )

    yearly_maps: dict[int, dict[str, float]] = {}
    yearly_meta: dict[int, tuple[str, str]] = {}
    yearly_history: list[YearlyFinancialSnapshot] = []

    for fy in annual_years:
        period_facts = pit_periods[(fy, "FY")]
        metric_vals = {m: f.value for m, f in period_facts.items()}
        yearly_maps[fy] = metric_vals
        period_end = max(f.period_end for f in period_facts.values())
        filed_at = max(f.filed_at for f in period_facts.values())
        yearly_meta[fy] = (period_end, filed_at)

        rev = metric_vals.get("revenue")
        gp = _resolve_gross_profit(metric_vals)
        ebit = metric_vals.get("operating_income")
        ni = metric_vals.get("net_income")
        ocf = metric_vals.get("operating_cash_flow")
        capex_raw = metric_vals.get("capex")
        capex = abs(capex_raw) if capex_raw is not None else None
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
        sbc = metric_vals.get("stock_based_comp")
        sbc_adj_fcf = (fcf - sbc) if (fcf is not None and sbc is not None) else fcf
        da = metric_vals.get("depreciation_amortization")
        ebitda = (ebit + abs(da)) if (ebit is not None and da is not None) else None
        debt = _resolve_total_debt(metric_vals)
        cash = _resolve_cash_total(metric_vals)
        net_debt = (debt - cash) if (debt is not None and cash is not None) else None
        roic_val, _, _ = _compute_roic(metric_vals)
        eq = metric_vals.get("shareholders_equity")
        roe_val = _safe_div(ni, eq) if (eq is not None and eq > 0) else None

        yearly_history.append(
            YearlyFinancialSnapshot(
                fiscal_year=fy,
                period_end=period_end,
                filed_at=filed_at,
                revenue=rev,
                gross_profit=gp,
                operating_income=ebit,
                net_income=ni,
                operating_cash_flow=ocf,
                capex=capex,
                free_cash_flow=fcf,
                sbc_adjusted_fcf=sbc_adj_fcf,
                ebitda=ebitda,
                stock_based_comp=sbc,
                interest_expense=abs(metric_vals["interest_expense"])
                if "interest_expense" in metric_vals
                else None,
                total_debt=debt,
                cash_total=cash,
                net_debt=net_debt,
                total_assets=metric_vals.get("total_assets"),
                total_liabilities=metric_vals.get("total_liabilities"),
                shareholders_equity=eq,
                shares_diluted=metric_vals.get("shares_diluted")
                or metric_vals.get("common_shares_outstanding"),
                roic=roic_val,
                roe=roe_val,
                gross_margin=_safe_div(gp, rev),
                operating_margin=_safe_div(ebit, rev),
                fcf_margin=_safe_div(fcf, rev),
            )
        )

    latest_fy = annual_years[-1]
    latest_snap = yearly_history[-1]
    curr_map = yearly_maps[latest_fy]
    prev_map = yearly_maps.get(annual_years[-2]) if len(annual_years) >= 2 else None
    prev_snap = yearly_history[-2] if len(yearly_history) >= 2 else None

    # Check for newer 4-quarter TTM series beyond latest FY
    reporting_basis: Literal["TTM", "FY", "INSUFFICIENT"] = "FY"
    quarter_keys = sorted((fy, fp) for (fy, fp) in pit_periods if fp in {"Q1", "Q2", "Q3", "Q4"})
    ttm_flows: dict[str, float] = {}
    if len(quarter_keys) >= 4:
        last_four = quarter_keys[-4:]
        newest_q_end = max(f.period_end for f in pit_periods[last_four[-1]].values())
        if newest_q_end > latest_snap.period_end:
            for flow_metric in (
                "revenue",
                "gross_profit",
                "operating_income",
                "net_income",
                "operating_cash_flow",
                "capex",
                "stock_based_comp",
                "depreciation_amortization",
                "interest_expense",
            ):
                vals = [
                    pit_periods[qk][flow_metric].value
                    for qk in last_four
                    if flow_metric in pit_periods[qk]
                ]
                if len(vals) == 4:
                    ttm_flows[flow_metric] = sum(vals)
            if "revenue" in ttm_flows:
                reporting_basis = "TTM"

    rev = ttm_flows.get("revenue", latest_snap.revenue)
    gp = ttm_flows.get("gross_profit", latest_snap.gross_profit)
    ebit = ttm_flows.get("operating_income", latest_snap.operating_income)
    ni = ttm_flows.get("net_income", latest_snap.net_income)
    ocf = ttm_flows.get("operating_cash_flow", latest_snap.operating_cash_flow)
    capex = abs(ttm_flows["capex"]) if "capex" in ttm_flows else latest_snap.capex
    fcf = (ocf - capex) if (ocf is not None and capex is not None) else latest_snap.free_cash_flow
    sbc = ttm_flows.get("stock_based_comp", latest_snap.stock_based_comp)
    sbc_adj_fcf = (fcf - sbc) if (fcf is not None and sbc is not None) else fcf
    da = (
        abs(ttm_flows["depreciation_amortization"])
        if "depreciation_amortization" in ttm_flows
        else (
            abs(curr_map["depreciation_amortization"])
            if "depreciation_amortization" in curr_map
            else None
        )
    )
    ebitda = (ebit + da) if (ebit is not None and da is not None) else latest_snap.ebitda
    ffo = (ni + da) if (ni is not None and da is not None) else None
    interest_exp = (
        abs(ttm_flows["interest_expense"])
        if "interest_expense" in ttm_flows
        else latest_snap.interest_expense
    )

    shares_diluted = curr_map.get("shares_diluted") or curr_map.get("common_shares_outstanding")
    common_shares = curr_map.get("common_shares_outstanding") or shares_diluted
    current_price = momentum.latest_price
    market_cap = (
        current_price * shares_diluted
        if (current_price is not None and shares_diluted is not None and shares_diluted > 0)
        else None
    )
    total_debt = latest_snap.total_debt
    cash_total = latest_snap.cash_total
    net_debt = latest_snap.net_debt
    minority = curr_map.get("minority_interest") or 0.0
    preferred = curr_map.get("preferred_stock") or 0.0
    enterprise_value = (
        market_cap + (total_debt or 0.0) + minority + preferred - (cash_total or 0.0)
        if market_cap is not None
        else None
    )

    # Multi-year growth & incremental ROIC
    snap_3y_ago = next((s for s in yearly_history if s.fiscal_year == latest_fy - 3), None)
    snap_5y_ago = next((s for s in yearly_history if s.fiscal_year == latest_fy - 4), None)
    rev_growth_1y = (
        _safe_div((latest_snap.revenue or 0.0) - prev_snap.revenue, abs(prev_snap.revenue))
        if (latest_snap.revenue is not None and prev_snap is not None and prev_snap.revenue)
        else None
    )
    rev_cagr_3y = (
        _cagr(snap_3y_ago.revenue, latest_snap.revenue, 3) if snap_3y_ago is not None else None
    )
    rev_cagr_5y = (
        _cagr(snap_5y_ago.revenue, latest_snap.revenue, 4) if snap_5y_ago is not None else None
    )
    ebit_cagr_3y = (
        _cagr(snap_3y_ago.operating_income, latest_snap.operating_income, 3)
        if snap_3y_ago is not None
        else None
    )
    fcf_cagr_3y = (
        _cagr(snap_3y_ago.free_cash_flow, latest_snap.free_cash_flow, 3)
        if snap_3y_ago is not None
        else None
    )
    op_margin_delta_3y = (
        latest_snap.operating_margin - snap_3y_ago.operating_margin
        if (
            latest_snap.operating_margin is not None
            and snap_3y_ago is not None
            and snap_3y_ago.operating_margin is not None
        )
        else None
    )

    roic_val, nopat_now, ic_now = _compute_roic(curr_map)
    inc_roic_3y: float | None = None
    if snap_3y_ago is not None and nopat_now is not None and ic_now is not None:
        _, nopat_old, ic_old = _compute_roic(yearly_maps[snap_3y_ago.fiscal_year])
        if nopat_old is not None and ic_old is not None and (ic_now - ic_old) > 0:
            inc_roic_3y = _safe_div(nopat_now - nopat_old, ic_now - ic_old)

    share_dilution_1y = (
        _safe_div(
            (latest_snap.shares_diluted or 0.0) - prev_snap.shares_diluted,
            prev_snap.shares_diluted,
        )
        if (
            latest_snap.shares_diluted is not None
            and prev_snap is not None
            and prev_snap.shares_diluted
            and prev_snap.shares_diluted > 0
        )
        else None
    )
    share_dilution_3y_cagr = (
        _cagr(snap_3y_ago.shares_diluted, latest_snap.shares_diluted, 3)
        if snap_3y_ago is not None
        else None
    )

    div_paid = abs(curr_map["dividends_paid"]) if "dividends_paid" in curr_map else 0.0
    buybacks = abs(curr_map["share_repurchases"]) if "share_repurchases" in curr_map else 0.0
    shareholder_yield: float | None = None
    if market_cap is not None and market_cap > 0:
        cash_return_yield = (div_paid + buybacks) / market_cap
        dilution_drag = max(0.0, share_dilution_1y or 0.0)
        shareholder_yield = cash_return_yield - dilution_drag

    neg_fcf_streak = 0
    for snap in reversed(yearly_history):
        if snap.free_cash_flow is not None and snap.free_cash_flow < 0:
            neg_fcf_streak += 1
        else:
            break

    # Forensics
    f_score, f_avail = _compute_piotroski(curr_map, prev_map)
    z_score, z_zone = _compute_altman_z(curr_map, market_cap, business_model)
    m_score, m_flag = _compute_beneish_m(curr_map, prev_map, business_model)
    avg_assets = (
        0.5 * (curr_map["total_assets"] + prev_map["total_assets"])
        if ("total_assets" in curr_map and prev_map is not None and "total_assets" in prev_map)
        else curr_map.get("total_assets")
    )
    sloan_accruals = (
        _safe_div(ni - ocf, avg_assets)
        if (ni is not None and ocf is not None and avg_assets and avg_assets > 0)
        else None
    )
    fcf_to_ni = _safe_div(fcf, ni) if (ni is not None and ni > 0) else None
    ocf_to_ni = _safe_div(ocf, ni) if (ni is not None and ni > 0) else None

    forensics = ForensicScores(
        piotroski_f_score=f_score,
        piotroski_available_components=f_avail,
        altman_z_score=z_score,
        altman_zone=z_zone,
        beneish_m_score=m_score,
        beneish_manipulation_flag=m_flag,
        sloan_accruals_ratio=sloan_accruals,
        fcf_to_net_income=fcf_to_ni,
        ocf_to_net_income=ocf_to_ni,
    )

    eq = latest_snap.shareholders_equity
    assets = latest_snap.total_assets
    interest_cov = (
        _safe_div(ebit, interest_exp) if (interest_exp is not None and interest_exp > 0) else None
    )
    net_debt_ebitda = (
        _safe_div(net_debt, ebitda)
        if (net_debt is not None and ebitda is not None and ebitda > 0)
        else None
    )
    current_ratio = _safe_div(curr_map.get("current_assets"), curr_map.get("current_liabilities"))

    # Track missing core metrics explicitly (never fabricate zeros)
    core_checks: dict[str, Any] = {
        "current_price": current_price,
        "revenue": rev,
        "operating_income": ebit,
        "net_income": ni,
        "operating_cash_flow": ocf,
        "free_cash_flow": fcf,
        "total_debt": total_debt,
        "cash_total": cash_total,
        "shareholders_equity": eq,
        "shares_diluted": shares_diluted,
    }
    missing = [name for name, val in core_checks.items() if val is None]
    completeness = (len(core_checks) - len(missing)) / len(core_checks)

    return QuantMetricsReport(
        ticker=normalized,
        as_of_date=as_of_date,
        business_model=business_model,
        reporting_basis=reporting_basis,
        latest_fiscal_year=latest_fy,
        latest_period_end=latest_snap.period_end,
        latest_filed_at=latest_snap.filed_at,
        current_price=current_price,
        shares_diluted=shares_diluted,
        common_shares_outstanding=common_shares,
        market_cap=market_cap,
        total_debt=total_debt,
        cash_total=cash_total,
        net_debt=net_debt,
        enterprise_value=enterprise_value,
        revenue=rev,
        gross_profit=gp,
        operating_income=ebit,
        net_income=ni,
        operating_cash_flow=ocf,
        capex=capex,
        free_cash_flow=fcf,
        sbc_adjusted_fcf=sbc_adj_fcf,
        ebitda=ebitda,
        ffo=ffo,
        stock_based_comp=sbc,
        interest_expense=interest_exp,
        shareholders_equity=eq,
        total_assets=assets,
        revenue_growth_1y=rev_growth_1y,
        revenue_cagr_3y=rev_cagr_3y,
        revenue_cagr_5y=rev_cagr_5y,
        operating_income_cagr_3y=ebit_cagr_3y,
        fcf_cagr_3y=fcf_cagr_3y,
        gross_margin=_safe_div(gp, rev),
        operating_margin=_safe_div(ebit, rev),
        net_margin=_safe_div(ni, rev),
        fcf_margin=_safe_div(fcf, rev),
        operating_margin_delta_3y=op_margin_delta_3y,
        roic=roic_val,
        incremental_roic_3y=inc_roic_3y,
        roe=_safe_div(ni, eq) if (eq is not None and eq > 0) else None,
        roa=_safe_div(ni, assets) if (assets is not None and assets > 0) else None,
        gross_profitability=_safe_div(gp, assets) if (assets is not None and assets > 0) else None,
        interest_coverage=interest_cov,
        net_debt_to_ebitda=net_debt_ebitda,
        debt_to_equity=_safe_div(total_debt, eq) if (eq is not None and eq > 0) else None,
        equity_to_assets=_safe_div(eq, assets) if (assets is not None and assets > 0) else None,
        current_ratio=current_ratio,
        share_dilution_1y=share_dilution_1y,
        share_dilution_3y_cagr=share_dilution_3y_cagr,
        sbc_to_revenue=_safe_div(sbc, rev),
        sbc_to_fcf=_safe_div(sbc, fcf) if (fcf is not None and fcf > 0) else None,
        shareholder_yield=shareholder_yield,
        consecutive_negative_fcf_years=neg_fcf_streak,
        fcf_yield=_safe_div(fcf, market_cap),
        sbc_adj_fcf_yield=_safe_div(sbc_adj_fcf, market_cap),
        earnings_yield=_safe_div(ni, market_cap),
        ev_to_ebit=_safe_div(enterprise_value, ebit) if (ebit is not None and ebit > 0) else None,
        ev_to_ebitda=_safe_div(enterprise_value, ebitda)
        if (ebitda is not None and ebitda > 0)
        else None,
        pe_ratio=_safe_div(market_cap, ni) if (ni is not None and ni > 0) else None,
        pb_ratio=_safe_div(market_cap, eq) if (eq is not None and eq > 0) else None,
        ev_to_sales=_safe_div(enterprise_value, rev) if (rev is not None and rev > 0) else None,
        price_to_ffo=_safe_div(market_cap, ffo) if (ffo is not None and ffo > 0) else None,
        forensics=forensics,
        momentum=momentum,
        insider_activity=insider_summary,
        yearly_history=yearly_history,
        missing_metrics=missing,
        data_completeness=round(completeness, 4),
    )
