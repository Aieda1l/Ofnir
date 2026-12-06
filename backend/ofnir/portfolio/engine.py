"""Pure-Python portfolio intelligence, shrunk covariance, stress testing, and actions."""

from __future__ import annotations

import math
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from ofnir.discovery.screener import RankedOpportunity
from ofnir.quant.fundamentals import QuantMetricsReport
from ofnir.quant.valuation import ValuationReport
from ofnir.risk.gate import RiskGateResult, RiskGateStatus
from ofnir.storage.models import PortfolioHolding, PriceBar

PortfolioAction = Literal["Buy", "Hold", "Watch", "Reduce", "Exit", "No-Action"]


class PortfolioConstraints(BaseModel):
    """Configurable capital-preservation and diversification limits."""

    max_position_weight: float = Field(default=0.20, gt=0.02, le=0.50)
    max_sector_weight: float = Field(default=0.35, gt=0.05, le=0.80)
    min_cash_weight: float = Field(default=0.05, ge=0.0, le=0.50)
    min_rebalance_delta: float = Field(default=0.025, ge=0.0, le=0.20)
    risk_free_rate: float = Field(default=0.0425, ge=0.0, le=0.15)
    passive_benchmark_cagr: float = Field(default=0.085, ge=0.0, le=0.20)
    transaction_cost_bps: float = Field(default=10.0, ge=0.0, le=200.0)
    short_term_tax_rate: float = Field(default=0.32, ge=0.0, le=0.55)
    long_term_tax_rate: float = Field(default=0.15, ge=0.0, le=0.35)
    shrinkage_intensity: float = Field(default=0.35, ge=0.0, le=1.0)


class CandidateResearchContext(BaseModel):
    """Bundled deterministic research inputs for portfolio-aware decision support."""

    ticker: str
    quant: QuantMetricsReport
    valuation: ValuationReport
    risk_gate: RiskGateResult
    opportunity: RankedOpportunity | None = None


class PositionAnalytics(BaseModel):
    """Single-position valuation, weight, risk, and tax analytics."""

    ticker: str
    sector: str
    shares: float
    avg_cost: float
    current_price: float
    market_value_usd: float
    weight: float
    unrealized_pnl_usd: float
    unrealized_return: float
    annualized_volatility: float | None = None
    beta_vs_benchmark: float | None = None
    exceeds_position_limit: bool = False
    long_term_tax_eligible: bool = False


class CovarianceSummary(BaseModel):
    """Constant-correlation shrunk covariance and diversification diagnostics."""

    tickers: list[str] = Field(default_factory=list)
    shrinkage_intensity: float = 0.35
    correlation_matrix: dict[str, dict[str, float]] = Field(default_factory=dict)
    shrunk_covariance_matrix: dict[str, dict[str, float]] = Field(default_factory=dict)
    average_pairwise_correlation: float | None = None
    portfolio_annualized_volatility: float | None = None
    effective_n_positions: float | None = None
    diversification_ratio: float | None = None


class StressTestScenario(BaseModel):
    """Deterministic macro/market drawdown stress scenario impact."""

    scenario_id: str
    name: str
    market_shock: float
    rate_shock_bps: int
    estimated_portfolio_return: float
    estimated_pnl_usd: float


class SizingRecommendation(BaseModel):
    """Comparison of equal-weight vs. inverse-volatility and capped target weights."""

    ticker: str
    current_weight: float
    equal_weight_target: float
    inverse_vol_target: float
    recommended_weight: float
    rationale: str


class PortfolioDecision(BaseModel):
    """Disciplined, opportunity-cost-aware and tax-aware position recommendation."""

    ticker: str
    action: PortfolioAction
    current_weight: float
    target_weight: float
    weight_delta: float
    risk_gate_status: RiskGateStatus
    expected_annual_return: float | None = None
    spread_over_risk_free: float | None = None
    spread_over_benchmark: float | None = None
    estimated_trade_value_usd: float = 0.0
    estimated_transaction_cost_usd: float = 0.0
    estimated_tax_impact_usd: float = 0.0
    rationale: str
    warnings: list[str] = Field(default_factory=list)


class PortfolioIntelligenceReport(BaseModel):
    """Complete portfolio-level risk, sizing, stress, and decision-support report."""

    as_of_date: str | None = None
    cash_usd: float
    equity_value_usd: float
    total_value_usd: float
    cash_weight: float
    positions: list[PositionAnalytics] = Field(default_factory=list)
    sector_weights: dict[str, float] = Field(default_factory=dict)
    concentration_alerts: list[str] = Field(default_factory=list)
    covariance: CovarianceSummary = Field(default_factory=CovarianceSummary)
    portfolio_beta: float | None = None
    historical_max_drawdown: float | None = None
    expected_shortfall_95_daily: float | None = None
    stress_tests: list[StressTestScenario] = Field(default_factory=list)
    sizing_recommendations: list[SizingRecommendation] = Field(default_factory=list)
    decisions: list[PortfolioDecision] = Field(default_factory=list)
    opportunity_cost_notes: list[str] = Field(default_factory=list)


def _daily_returns_map(bars: list[PriceBar], as_of_date: str | None = None) -> dict[str, float]:
    filtered = [
        b for b in bars if (as_of_date is None or b.trade_date <= as_of_date) and b.adj_close > 0
    ]
    filtered.sort(key=lambda b: b.trade_date)
    out: dict[str, float] = {}
    for idx in range(1, len(filtered)):
        prev = filtered[idx - 1].adj_close
        curr = filtered[idx].adj_close
        if prev > 0:
            out[filtered[idx].trade_date] = (curr / prev) - 1.0
    return out


def _mean(xs: list[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def _sample_cov(xs: list[float], ys: list[float]) -> float:
    n = min(len(xs), len(ys))
    if n < 2:
        return 0.0
    mx = _mean(xs[:n])
    my = _mean(ys[:n])
    return sum((xs[i] - mx) * (ys[i] - my) for i in range(n)) / (n - 1)


def compute_shrunk_covariance(
    returns_by_ticker: dict[str, dict[str, float]],
    weights_by_ticker: dict[str, float],
    shrinkage_intensity: float = 0.35,
) -> CovarianceSummary:
    """Compute constant-correlation shrunk annual covariance and portfolio volatility."""
    tickers = sorted(t for t, w in weights_by_ticker.items() if w > 0)
    if not tickers:
        return CovarianceSummary(shrinkage_intensity=shrinkage_intensity)

    total_eq_w = sum(weights_by_ticker[t] for t in tickers)
    eff_n = (
        round(1.0 / sum((weights_by_ticker[t] / total_eq_w) ** 2 for t in tickers), 2)
        if total_eq_w > 0
        else None
    )

    common_dates = sorted(
        set.intersection(*(set(returns_by_ticker.get(t, {}).keys()) for t in tickers))
    )
    sample_cov: dict[tuple[str, str], float] = {}
    sample_std: dict[str, float] = {}
    sample_corr: dict[tuple[str, str], float] = {}

    for t in tickers:
        series = returns_by_ticker.get(t, {})
        vals = (
            [series[d] for d in common_dates] if len(common_dates) >= 20 else list(series.values())
        )
        var_daily = _sample_cov(vals, vals) if len(vals) >= 2 else (0.25**2) / 252.0
        ann_var = max(1e-6, var_daily * 252.0)
        sample_cov[(t, t)] = ann_var
        sample_std[t] = math.sqrt(ann_var)
        sample_corr[(t, t)] = 1.0

    pair_corrs: list[float] = []
    for i, t1 in enumerate(tickers):
        for j in range(i + 1, len(tickers)):
            t2 = tickers[j]
            s1 = returns_by_ticker.get(t1, {})
            s2 = returns_by_ticker.get(t2, {})
            shared = sorted(set(s1.keys()) & set(s2.keys()))
            if len(shared) >= 20:
                c_daily = _sample_cov([s1[d] for d in shared], [s2[d] for d in shared])
                c_ann = c_daily * 252.0
            else:
                c_ann = 0.35 * sample_std[t1] * sample_std[t2]
            denom = sample_std[t1] * sample_std[t2]
            corr = max(-0.95, min(0.95, c_ann / denom)) if denom > 0 else 0.0
            sample_cov[(t1, t2)] = c_ann
            sample_cov[(t2, t1)] = c_ann
            sample_corr[(t1, t2)] = corr
            sample_corr[(t2, t1)] = corr
            pair_corrs.append(corr)

    avg_corr = _mean(pair_corrs) if pair_corrs else 0.0
    lam = max(0.0, min(1.0, shrinkage_intensity))

    corr_matrix: dict[str, dict[str, float]] = {t: {} for t in tickers}
    shrunk_cov: dict[str, dict[str, float]] = {t: {} for t in tickers}
    for t1 in tickers:
        for t2 in tickers:
            if t1 == t2:
                cov_val = sample_cov[(t1, t1)]
                corr_val = 1.0
            else:
                target_cov = avg_corr * sample_std[t1] * sample_std[t2]
                cov_val = (1.0 - lam) * sample_cov[(t1, t2)] + lam * target_cov
                corr_val = (1.0 - lam) * sample_corr[(t1, t2)] + lam * avg_corr
            shrunk_cov[t1][t2] = round(cov_val, 6)
            corr_matrix[t1][t2] = round(corr_val, 4)

    port_var = 0.0
    weighted_vol_sum = 0.0
    for t1 in tickers:
        w1 = weights_by_ticker[t1]
        weighted_vol_sum += w1 * sample_std[t1]
        for t2 in tickers:
            w2 = weights_by_ticker[t2]
            port_var += w1 * w2 * shrunk_cov[t1][t2]
    port_vol = math.sqrt(max(0.0, port_var))
    div_ratio = round(weighted_vol_sum / port_vol, 4) if port_vol > 1e-6 else None

    return CovarianceSummary(
        tickers=tickers,
        shrinkage_intensity=lam,
        correlation_matrix=corr_matrix,
        shrunk_covariance_matrix=shrunk_cov,
        average_pairwise_correlation=round(avg_corr, 4) if pair_corrs else None,
        portfolio_annualized_volatility=round(port_vol, 4),
        effective_n_positions=eff_n,
        diversification_ratio=div_ratio,
    )


def _expected_annual_return(ctx: CandidateResearchContext) -> float | None:
    for scen in ctx.valuation.scenarios:
        if scen.horizon == "3y" and scen.expected_cagr is not None:
            return scen.expected_cagr
    for scen in ctx.valuation.scenarios:
        if scen.expected_cagr is not None:
            return scen.expected_cagr
    return None


def _is_long_term_holding(acquired_at: str | None, as_of_date: str | None) -> bool:
    if not acquired_at:
        return False
    try:
        acq = date.fromisoformat(acquired_at[:10])
        ref = date.fromisoformat(as_of_date[:10]) if as_of_date else date.today()
        return (ref - acq).days >= 365
    except ValueError:
        return False


def _compute_portfolio_tail_risk(
    weights_by_ticker: dict[str, float],
    returns_by_ticker: dict[str, dict[str, float]],
) -> tuple[float | None, float | None]:
    """Return (historical_max_drawdown, daily_expected_shortfall_95) for held weights."""
    active = [t for t, w in weights_by_ticker.items() if w > 0 and returns_by_ticker.get(t)]
    if not active:
        return None, None
    all_dates = sorted(set.union(*(set(returns_by_ticker[t].keys()) for t in active)))
    port_returns: list[float] = []
    for d in all_dates:
        day_ret = 0.0
        covered = 0.0
        for t in active:
            if d in returns_by_ticker[t]:
                day_ret += weights_by_ticker[t] * returns_by_ticker[t][d]
                covered += weights_by_ticker[t]
        if covered > 0:
            port_returns.append(day_ret)
    if len(port_returns) < 10:
        return None, None

    equity = 1.0
    peak = 1.0
    max_dd = 0.0
    for r in port_returns:
        equity *= 1.0 + r
        if equity > peak:
            peak = equity
        dd = (equity / peak) - 1.0
        if dd < max_dd:
            max_dd = dd

    sorted_rets = sorted(port_returns)
    tail_n = max(1, int(math.ceil(0.05 * len(sorted_rets))))
    es_95 = sum(sorted_rets[:tail_n]) / tail_n
    return round(max_dd, 4), round(es_95, 4)


def evaluate_portfolio(
    holdings: list[PortfolioHolding],
    cash_usd: float,
    price_bars_by_ticker: dict[str, list[PriceBar]],
    *,  # keyword-only
    benchmark_bars: list[PriceBar] | None = None,
    candidates: list[CandidateResearchContext] | None = None,
    constraints: PortfolioConstraints | None = None,
    as_of_date: str | None = None,
) -> PortfolioIntelligenceReport:
    """Compute portfolio risk, covariance, stress tests, sizing, and disciplined actions."""
    cfg = constraints or PortfolioConstraints()
    cash = max(0.0, cash_usd)
    cand_map = {c.ticker.upper(): c for c in (candidates or [])}
    returns_map = {
        t.upper(): _daily_returns_map(bars, as_of_date=as_of_date)
        for t, bars in price_bars_by_ticker.items()
    }
    bench_returns = (
        _daily_returns_map(benchmark_bars, as_of_date=as_of_date) if benchmark_bars else {}
    )

    if not bench_returns and returns_map:
        all_dates = sorted(set.union(*(set(r.keys()) for r in returns_map.values())))
        for d in all_dates:
            vals = [r[d] for r in returns_map.values() if d in r]
            if vals:
                bench_returns[d] = _mean(vals)

    latest_prices: dict[str, float] = {}
    for t, bars in price_bars_by_ticker.items():
        pit_bars = [b for b in bars if as_of_date is None or b.trade_date <= as_of_date]
        if pit_bars:
            pit_bars.sort(key=lambda b: b.trade_date)
            latest_prices[t.upper()] = pit_bars[-1].adj_close

    equity_value = 0.0
    raw_positions: list[tuple[PortfolioHolding, float, float]] = []
    for h in holdings:
        if h.shares <= 0:
            continue
        px = latest_prices.get(h.ticker.upper(), h.avg_cost)
        mv = h.shares * px
        equity_value += mv
        raw_positions.append((h, px, mv))

    total_value = cash + equity_value
    cash_weight = round(cash / total_value, 4) if total_value > 0 else 1.0

    positions: list[PositionAnalytics] = []
    weights_by_ticker: dict[str, float] = {}
    sector_weights: dict[str, float] = {}
    concentration_alerts: list[str] = []
    weighted_beta_num = 0.0
    weighted_beta_den = 0.0

    for h, px, mv in raw_positions:
        t = h.ticker.upper()
        w = mv / total_value if total_value > 0 else 0.0
        weights_by_ticker[t] = w
        sector_weights[h.sector] = sector_weights.get(h.sector, 0.0) + w

        ret_series = returns_map.get(t, {})
        ann_vol = None
        if len(ret_series) >= 20:
            vals = list(ret_series.values())
            ann_vol = round(math.sqrt(max(0.0, _sample_cov(vals, vals) * 252.0)), 4)

        beta = None
        shared_bench = sorted(set(ret_series.keys()) & set(bench_returns.keys()))
        if len(shared_bench) >= 20:
            b_vals = [bench_returns[d] for d in shared_bench]
            t_vals = [ret_series[d] for d in shared_bench]
            b_var = _sample_cov(b_vals, b_vals)
            if b_var > 1e-10:
                beta = round(_sample_cov(t_vals, b_vals) / b_var, 3)
                weighted_beta_num += w * beta
                weighted_beta_den += w

        exceeds_pos = w > cfg.max_position_weight
        if exceeds_pos:
            concentration_alerts.append(
                f"{t} weight ({w:.1%}) exceeds single-position cap ({cfg.max_position_weight:.0%})."
            )
        cost_basis = h.shares * h.avg_cost
        pnl = mv - cost_basis
        positions.append(
            PositionAnalytics(
                ticker=t,
                sector=h.sector,
                shares=h.shares,
                avg_cost=h.avg_cost,
                current_price=round(px, 4),
                market_value_usd=round(mv, 2),
                weight=round(w, 4),
                unrealized_pnl_usd=round(pnl, 2),
                unrealized_return=round((px / h.avg_cost) - 1.0, 4),
                annualized_volatility=ann_vol,
                beta_vs_benchmark=beta,
                exceeds_position_limit=exceeds_pos,
                long_term_tax_eligible=_is_long_term_holding(h.acquired_at, as_of_date),
            )
        )

    sector_weights = {k: round(v, 4) for k, v in sorted(sector_weights.items())}
    for sec, sw in sector_weights.items():
        if sw > cfg.max_sector_weight:
            concentration_alerts.append(
                f"Sector '{sec}' weight ({sw:.1%}) exceeds sector cap "
                f"({cfg.max_sector_weight:.0%})."
            )
    if cash_weight < cfg.min_cash_weight and total_value > 0:
        concentration_alerts.append(
            f"Cash buffer ({cash_weight:.1%}) is below minimum target ({cfg.min_cash_weight:.0%})."
        )

    covariance = compute_shrunk_covariance(
        returns_map, weights_by_ticker, shrinkage_intensity=cfg.shrinkage_intensity
    )
    portfolio_beta = (
        round(weighted_beta_num / weighted_beta_den, 3) if weighted_beta_den > 0 else None
    )
    max_dd, es_95 = _compute_portfolio_tail_risk(weights_by_ticker, returns_map)

    eff_beta = portfolio_beta if portfolio_beta is not None else 1.0
    eq_share = equity_value / total_value if total_value > 0 else 0.0
    stress_specs = [
        ("equity_correction_20", "Equity Market Correction (-20%)", -0.20, 0),
        ("gfc_drawdown_40", "Severe Recession Drawdown (-40%)", -0.40, -150),
        ("rate_shock_plus_200bps", "Inflation & +200bps Rate Shock", -0.15, 200),
        ("stagflation_shock", "Stagflation & Credit Spread Widening", -0.28, 125),
    ]
    stress_tests: list[StressTestScenario] = []
    for sid, name, m_shock, rate_bps in stress_specs:
        rate_drag = -0.025 * (rate_bps / 100.0) if rate_bps > 0 else 0.0
        est_ret = max(-0.95, eq_share * (eff_beta * m_shock + rate_drag))
        stress_tests.append(
            StressTestScenario(
                scenario_id=sid,
                name=name,
                market_shock=m_shock,
                rate_shock_bps=rate_bps,
                estimated_portfolio_return=round(est_ret, 4),
                estimated_pnl_usd=round(total_value * est_ret, 2),
            )
        )

    investable_budget = max(0.0, 1.0 - cfg.min_cash_weight)
    eligible_tickers: list[str] = []
    vol_by_ticker: dict[str, float] = {}
    for pos in positions:
        ctx = cand_map.get(pos.ticker)
        if ctx is None or ctx.risk_gate.status != "VETO":
            eligible_tickers.append(pos.ticker)
            vol_by_ticker[pos.ticker] = max(0.10, pos.annualized_volatility or 0.25)
    for t, ctx in sorted(cand_map.items()):
        if t in eligible_tickers:
            continue
        if ctx.risk_gate.status == "CLEAR" and ctx.valuation.valuation_tier == "undervalued":
            eligible_tickers.append(t)
            vol_by_ticker[t] = max(0.10, ctx.quant.momentum.annualized_volatility or 0.25)

    sizing_recs: list[SizingRecommendation] = []
    if eligible_tickers:
        eq_w = min(cfg.max_position_weight, investable_budget / len(eligible_tickers))
        inv_vols = {t: 1.0 / vol_by_ticker[t] for t in eligible_tickers}
        inv_sum = sum(inv_vols.values())
        for t in sorted(eligible_tickers):
            iv_w = min(cfg.max_position_weight, investable_budget * (inv_vols[t] / inv_sum))
            ctx = cand_map.get(t)
            qual_mult = 1.0
            if ctx is not None:
                if ctx.risk_gate.status == "CAUTION":
                    qual_mult = 0.60
                elif ctx.valuation.valuation_tier == "expensive":
                    qual_mult = 0.65
                elif ctx.valuation.valuation_tier == "undervalued":
                    qual_mult = 1.15
            rec_w = min(cfg.max_position_weight, round(0.5 * eq_w + 0.5 * iv_w, 4) * qual_mult)
            sizing_recs.append(
                SizingRecommendation(
                    ticker=t,
                    current_weight=round(weights_by_ticker.get(t, 0.0), 4),
                    equal_weight_target=round(eq_w, 4),
                    inverse_vol_target=round(iv_w, 4),
                    recommended_weight=round(rec_w, 4),
                    rationale=(
                        f"50/50 blend of equal-weight ({eq_w:.1%}) and inverse-vol "
                        f"({iv_w:.1%}) adjusted for risk gate and valuation, capped at "
                        f"{cfg.max_position_weight:.0%}."
                    ),
                )
            )

    sizing_by_ticker = {s.ticker: s.recommended_weight for s in sizing_recs}
    pos_by_ticker = {p.ticker: p for p in positions}
    all_decision_tickers = sorted(set(pos_by_ticker.keys()) | set(cand_map.keys()))

    decisions: list[PortfolioDecision] = []
    opportunity_notes: list[str] = [
        f"Risk-free hurdle: {cfg.risk_free_rate:.2%}; passive equity benchmark hurdle: "
        f"{cfg.passive_benchmark_cagr:.2%}."
    ]

    for t in all_decision_tickers:
        pos = pos_by_ticker.get(t)
        ctx = cand_map.get(t)
        cur_w = pos.weight if pos else 0.0
        risk_status: RiskGateStatus = ctx.risk_gate.status if ctx else "INSUFFICIENT_DATA"
        exp_ret = _expected_annual_return(ctx) if ctx else None
        spread_rf = round(exp_ret - cfg.risk_free_rate, 4) if exp_ret is not None else None
        spread_bm = round(exp_ret - cfg.passive_benchmark_cagr, 4) if exp_ret is not None else None
        warnings: list[str] = []

        target_w = sizing_by_ticker.get(t, cur_w)
        action: PortfolioAction = "No-Action"
        rationale = "Within target tolerances; avoid unnecessary turnover."

        if risk_status == "VETO":
            target_w = 0.0
            action = "Exit" if cur_w > 0 else "No-Action"
            rationale = "Hard Risk Gate VETO active: exit existing exposure and block new capital."
            warnings.append("Non-overridable Hard Risk Gate VETO.")
        elif risk_status == "INSUFFICIENT_DATA":
            target_w = cur_w
            action = "Watch" if cur_w == 0 else "Hold"
            rationale = "Insufficient verified financial data to initiate or expand position."
            warnings.append("Missing required fundamental inputs.")
        elif pos is not None:
            if cur_w > cfg.max_position_weight + cfg.min_rebalance_delta:
                target_w = cfg.max_position_weight
                action = "Reduce"
                rationale = (
                    f"Position weight ({cur_w:.1%}) exceeds {cfg.max_position_weight:.0%} limit; "
                    "trim to restore diversification."
                )
            elif (
                ctx is not None
                and ctx.valuation.valuation_tier == "expensive"
                and exp_ret is not None
                and exp_ret < cfg.risk_free_rate
            ):
                target_w = max(0.0, round(cur_w * 0.5, 4))
                action = "Reduce"
                rationale = (
                    f"Expected return ({exp_ret:.1%}) sits below risk-free hurdle "
                    f"({cfg.risk_free_rate:.1%}); trim into cash or higher-MoS ideas."
                )
            elif abs(target_w - cur_w) < cfg.min_rebalance_delta:
                target_w = cur_w
                action = "Hold"
                rationale = "Position delta inside no-trade band; hold to avoid friction and taxes."
            elif target_w > cur_w and (spread_bm is None or spread_bm > 0.015):
                action = "Buy"
                rationale = "Attractive margin of safety and expected return above passive hurdle."
            else:
                target_w = cur_w
                action = "Hold"
                rationale = "Thesis intact and risk gate clear; maintain current allocation."
        else:
            if (
                ctx is not None
                and risk_status == "CLEAR"
                and ctx.valuation.valuation_tier == "undervalued"
                and (exp_ret is None or exp_ret >= cfg.passive_benchmark_cagr)
            ):
                sec = ctx.opportunity.sector if ctx.opportunity else "Unclassified"
                sec_room = max(0.0, cfg.max_sector_weight - sector_weights.get(sec, 0.0))
                target_w = round(min(target_w or cfg.max_position_weight * 0.5, sec_room), 4)
                if target_w >= cfg.min_rebalance_delta:
                    action = "Buy"
                    rationale = "Undervalued, CLEAR risk gate, and expected return beats benchmark."
                else:
                    target_w = 0.0
                    action = "Watch"
                    rationale = f"Sector '{sec}' is at concentration cap; keep on Watch."
                    warnings.append(f"Sector cap reached for {sec}.")
            elif ctx is not None and ctx.valuation.business_quality_tier == "high":
                target_w = 0.0
                action = "Watch"
                rationale = (
                    "High-quality business but valuation lacks margin of safety vs benchmark."
                )
            else:
                target_w = 0.0
                action = "No-Action"
                rationale = "Insufficient risk-adjusted edge over passive benchmark or cash."

        delta = round(target_w - cur_w, 4)
        trade_val = round(abs(delta) * total_value, 2) if total_value > 0 else 0.0
        tcost = round(trade_val * (cfg.transaction_cost_bps / 10_000.0), 2)
        tax_est = 0.0
        if pos is not None and delta < 0 and pos.unrealized_pnl_usd > 0 and pos.weight > 0:
            frac_sold = min(1.0, abs(delta) / pos.weight)
            rate = cfg.long_term_tax_rate if pos.long_term_tax_eligible else cfg.short_term_tax_rate
            tax_est = round(pos.unrealized_pnl_usd * frac_sold * rate, 2)

        decisions.append(
            PortfolioDecision(
                ticker=t,
                action=action,
                current_weight=round(cur_w, 4),
                target_weight=round(target_w, 4),
                weight_delta=delta,
                risk_gate_status=risk_status,
                expected_annual_return=exp_ret,
                spread_over_risk_free=spread_rf,
                spread_over_benchmark=spread_bm,
                estimated_trade_value_usd=trade_val,
                estimated_transaction_cost_usd=tcost,
                estimated_tax_impact_usd=tax_est,
                rationale=rationale,
                warnings=warnings,
            )
        )

    return PortfolioIntelligenceReport(
        as_of_date=as_of_date,
        cash_usd=round(cash, 2),
        equity_value_usd=round(equity_value, 2),
        total_value_usd=round(total_value, 2),
        cash_weight=cash_weight,
        positions=positions,
        sector_weights=sector_weights,
        concentration_alerts=concentration_alerts,
        covariance=covariance,
        portfolio_beta=portfolio_beta,
        historical_max_drawdown=max_dd,
        expected_shortfall_95_daily=es_95,
        stress_tests=stress_tests,
        sizing_recommendations=sizing_recs,
        decisions=decisions,
        opportunity_cost_notes=opportunity_notes,
    )
