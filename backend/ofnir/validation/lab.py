"""Point-in-time walk-forward Validation Laboratory and prospective paper-portfolio engine."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field

from ofnir.discovery import UniverseCandidateInput, run_opportunity_discovery
from ofnir.quant import compute_quant_metrics, compute_valuation
from ofnir.risk import evaluate_hard_risk_gate
from ofnir.storage.models import (
    FilingChunk,
    FinancialFact,
    InsiderTransaction,
    PaperPortfolioSnapshot,
    PaperTradeRecord,
    PriceBar,
    SecurityMasterRecord,
    ValidationExperimentRecord,
)

StrategyId = Literal[
    "passive_index",
    "equal_weight",
    "value_quality",
    "qvm_multifactor",
    "qvm_with_risk_gate",
    "full_ofnir",
]

STRATEGY_VERSION = "ofnir-val-v1.0"


class HistoricalSecurityData(BaseModel):
    """Self-contained historical dataset for one ticker used in PIT simulation."""

    ticker: str
    facts: list[FinancialFact] = Field(default_factory=list)
    price_bars: list[PriceBar] = Field(default_factory=list)
    filing_chunks: list[FilingChunk] = Field(default_factory=list)
    insider_transactions: list[InsiderTransaction] = Field(default_factory=list)
    security_master: SecurityMasterRecord | None = None


class ValidationConfig(BaseModel):
    """Explicit simulation assumptions, friction parameters, and bias guardrails."""

    initial_capital_usd: float = Field(default=100_000.0, gt=0.0)
    rebalance_every_n_days: int = Field(default=21, ge=5, le=126)
    top_k: int = Field(default=4, ge=1, le=50)
    commission_bps: float = Field(default=2.0, ge=0.0, le=100.0)
    slippage_bps: float = Field(default=8.0, ge=0.0, le=200.0)
    risk_free_rate: float = Field(default=0.0425, ge=0.0, le=0.15)
    min_history_bars: int = Field(default=60, ge=20, le=252)
    includes_delisted_securities: bool = False


class EquityCurvePoint(BaseModel):
    """Daily mark-to-market equity point for one simulated strategy."""

    trade_date: str
    equity_usd: float
    cumulative_return: float
    drawdown: float


class StrategyPerformanceMetrics(BaseModel):
    """Comprehensive risk-adjusted return, drawdown, friction, and benchmark metrics."""

    strategy_id: StrategyId
    strategy_version: str = STRATEGY_VERSION
    start_date: str
    end_date: str
    trading_days: int
    initial_capital_usd: float
    final_equity_usd: float
    total_return: float
    cagr: float
    annualized_volatility: float
    sharpe_ratio: float | None = None
    sortino_ratio: float | None = None
    information_ratio: float | None = None
    benchmark_relative_return: float | None = None
    max_drawdown: float
    max_drawdown_duration_days: int
    turnover_ratio: float
    total_transaction_costs_usd: float
    win_rate_daily: float
    profit_factor: float | None = None
    rebalance_count: int
    trade_count: int


class StrategyRunResult(BaseModel):
    """Full simulation output for one strategy including trades and equity curve."""

    metrics: StrategyPerformanceMetrics
    equity_curve: list[EquityCurvePoint] = Field(default_factory=list)
    trades: list[PaperTradeRecord] = Field(default_factory=list)


class ValidationLabReport(BaseModel):
    """Comparative walk-forward evaluation across competing strategies with bias disclosures."""

    as_of_start: str
    as_of_end: str
    universe_tickers: list[str]
    config: ValidationConfig
    strategy_results: dict[StrategyId, StrategyRunResult] = Field(default_factory=dict)
    bias_disclosures: list[str] = Field(default_factory=list)
    leaderboard_by_sharpe: list[StrategyId] = Field(default_factory=list)
    summary: str = ""


def _price_lookup(
    bars_by_ticker: dict[str, list[PriceBar]],
) -> tuple[list[str], dict[str, dict[str, float]]]:
    px_map: dict[str, dict[str, float]] = {}
    date_set: set[str] = set()
    for t, bars in bars_by_ticker.items():
        tu = t.upper()
        px_map[tu] = {}
        for b in bars:
            if b.adj_close > 0:
                px_map[tu][b.trade_date] = b.adj_close
                date_set.add(b.trade_date)
    return sorted(date_set), px_map


def _select_target_weights(
    strategy_id: StrategyId,
    as_of_date: str,
    securities: list[HistoricalSecurityData],
    top_k: int,
) -> dict[str, float]:
    """Compute strictly point-in-time target weights using only data <= as_of_date."""
    # Filter active securities with at least one bar on/before as_of_date
    active_secs: list[HistoricalSecurityData] = []
    for sec in securities:
        if (
            sec.security_master
            and sec.security_master.delisted_date
            and sec.security_master.delisted_date <= as_of_date
        ):
            continue
        if any(b.trade_date <= as_of_date for b in sec.price_bars):
            active_secs.append(sec)
    if not active_secs:
        return {}

    if strategy_id in ("passive_index", "equal_weight"):
        if strategy_id == "equal_weight":
            w = 1.0 / len(active_secs)
            return {s.ticker.upper(): w for s in active_secs}
        # Cap-weighted proxy using PIT diluted shares * PIT price when available
        caps: dict[str, float] = {}
        for s in active_secs:
            pit_bars = [b for b in s.price_bars if b.trade_date <= as_of_date]
            pit_bars.sort(key=lambda b: b.trade_date)
            px = pit_bars[-1].adj_close
            pit_shares = [
                f
                for f in s.facts
                if f.metric == "shares_diluted" and f.filed_at <= as_of_date and f.value > 0
            ]
            pit_shares.sort(key=lambda f: (f.period_end, f.filed_at))
            shares = pit_shares[-1].value if pit_shares else 1.0
            caps[s.ticker.upper()] = px * shares
        tot = sum(caps.values())
        return {t: c / tot for t, c in caps.items()} if tot > 0 else {}

    # Build PIT quant, valuation, risk, and discovery inputs strictly <= as_of_date
    candidates: list[UniverseCandidateInput] = []
    for s in active_secs:
        pit_facts = [f for f in s.facts if f.filed_at <= as_of_date]
        pit_bars = [b for b in s.price_bars if b.trade_date <= as_of_date]
        pit_chunks = [c for c in s.filing_chunks if c.filed_at <= as_of_date]
        pit_insiders = [i for i in s.insider_transactions if i.filed_at <= as_of_date]
        bm = s.security_master.business_model if s.security_master else "operating"
        quant = compute_quant_metrics(
            ticker=s.ticker,
            facts=pit_facts,
            price_bars=pit_bars,
            business_model=bm,
            insider_transactions=pit_insiders,
            as_of_date=as_of_date,
        )
        val = compute_valuation(quant)
        risk = evaluate_hard_risk_gate(quant, pit_chunks)
        candidates.append(
            UniverseCandidateInput(
                ticker=s.ticker,
                quant=quant,
                valuation=val,
                risk_gate=risk,
                security_master=s.security_master,
            )
        )

    disc = run_opportunity_discovery(candidates, as_of_date=as_of_date)
    opps = disc.opportunities
    if not opps:
        return {}

    if strategy_id == "value_quality":
        scored = []
        for o in opps:
            q_s = o.pillars.quality_score or 0.0
            v_s = o.pillars.valuation_score or 0.0
            scored.append((0.5 * q_s + 0.5 * v_s, o.ticker))
        scored.sort(key=lambda x: (-x[0], x[1]))
        chosen = [t for _, t in scored[:top_k]]
        return {t: 1.0 / len(chosen) for t in chosen} if chosen else {}

    if strategy_id == "qvm_multifactor":
        # Pure multifactor WITHOUT hard risk gate exclusion (ablation baseline)
        scored = []
        for o in opps:
            vals = [
                s
                for s in (
                    o.pillars.quality_score,
                    o.pillars.valuation_score,
                    o.pillars.momentum_score,
                )
                if s is not None
            ]
            score = sum(vals) / len(vals) if vals else 0.0
            scored.append((score, o.ticker))
        scored.sort(key=lambda x: (-x[0], x[1]))
        chosen = [t for _, t in scored[:top_k]]
        return {t: 1.0 / len(chosen) for t in chosen} if chosen else {}

    if strategy_id == "qvm_with_risk_gate":
        eligible = [o for o in opps if o.risk_gate_status != "VETO" and o.eligibility.eligible]
        eligible.sort(key=lambda o: (-(o.long_term_score or 0.0), o.ticker))
        chosen = [o.ticker for o in eligible[:top_k]]
        return {t: 1.0 / len(chosen) for t in chosen} if chosen else {}

    # full_ofnir: risk-gated + value-trap exclusion + inverse-vol & priority weighting
    cand_by_t = {c.ticker.upper(): c for c in candidates}
    qualified = [
        o
        for o in opps
        if o.risk_gate_status != "VETO"
        and o.eligibility.eligible
        and "potential_value_trap" not in o.archetypes.tags
        and o.research_priority_score >= 45.0
    ]
    qualified.sort(key=lambda o: (-o.research_priority_score, o.ticker))
    selected = qualified[:top_k]
    if not selected:
        return {}  # Hold 100% cash when nothing passes Ofnir risk & quality standards

    # Inverse-volatility weighted up to 35% cap per position, keeping 5% cash reserve
    inv_vols: dict[str, float] = {}
    for o in selected:
        vol = cand_by_t[o.ticker].quant.momentum.annualized_volatility or 0.25
        inv_vols[o.ticker] = 1.0 / max(0.10, vol)
    inv_sum = sum(inv_vols.values())
    investable = 0.95
    return {t: min(0.35, investable * (iv / inv_sum)) for t, iv in inv_vols.items()}


def _compute_strategy_metrics(
    strategy_id: StrategyId,
    initial_capital: float,
    curve: list[EquityCurvePoint],
    trades: list[PaperTradeRecord],
    rebalance_count: int,
    risk_free_rate: float,
    benchmark_daily_returns: list[float] | None = None,
) -> StrategyPerformanceMetrics:
    if not curve:
        return StrategyPerformanceMetrics(
            strategy_id=strategy_id,
            start_date="",
            end_date="",
            trading_days=0,
            initial_capital_usd=initial_capital,
            final_equity_usd=initial_capital,
            total_return=0.0,
            cagr=0.0,
            annualized_volatility=0.0,
            max_drawdown=0.0,
            max_drawdown_duration_days=0,
            turnover_ratio=0.0,
            total_transaction_costs_usd=0.0,
            win_rate_daily=0.0,
            rebalance_count=rebalance_count,
            trade_count=len(trades),
        )

    final_eq = curve[-1].equity_usd
    total_ret = (final_eq / initial_capital) - 1.0
    n_days = max(1, len(curve) - 1)
    years = n_days / 252.0
    cagr = (
        ((final_eq / initial_capital) ** (1.0 / years) - 1.0) if years > 0 and final_eq > 0 else 0.0
    )

    daily_rets: list[float] = []
    for idx in range(1, len(curve)):
        prev_eq = curve[idx - 1].equity_usd
        if prev_eq > 0:
            daily_rets.append((curve[idx].equity_usd / prev_eq) - 1.0)

    mean_d = sum(daily_rets) / len(daily_rets) if daily_rets else 0.0
    var_d = (
        sum((r - mean_d) ** 2 for r in daily_rets) / (len(daily_rets) - 1)
        if len(daily_rets) >= 2
        else 0.0
    )
    ann_vol = math.sqrt(max(0.0, var_d * 252.0))
    rf_daily = risk_free_rate / 252.0
    sharpe = round(((mean_d - rf_daily) * 252.0) / ann_vol, 4) if ann_vol > 1e-8 else None

    downside = [min(0.0, r - rf_daily) ** 2 for r in daily_rets]
    down_dev = math.sqrt((sum(downside) / len(downside)) * 252.0) if downside else 0.0
    sortino = round(((mean_d - rf_daily) * 252.0) / down_dev, 4) if down_dev > 1e-8 else None

    info_ratio = None
    bench_rel = None
    if benchmark_daily_returns and len(benchmark_daily_returns) == len(daily_rets):
        active_rets = [daily_rets[i] - benchmark_daily_returns[i] for i in range(len(daily_rets))]
        mean_a = sum(active_rets) / len(active_rets)
        var_a = (
            sum((r - mean_a) ** 2 for r in active_rets) / (len(active_rets) - 1)
            if len(active_rets) >= 2
            else 0.0
        )
        te = math.sqrt(max(0.0, var_a * 252.0))
        if te > 1e-8:
            info_ratio = round((mean_a * 252.0) / te, 4)
        bench_eq = 1.0
        for br in benchmark_daily_returns:
            bench_eq *= 1.0 + br
        bench_rel = round(total_ret - (bench_eq - 1.0), 4)

    max_dd = min(pt.drawdown for pt in curve)
    cur_dur = 0
    max_dur = 0
    for pt in curve:
        if pt.drawdown < 0:
            cur_dur += 1
            if cur_dur > max_dur:
                max_dur = cur_dur
        else:
            cur_dur = 0

    avg_eq = sum(pt.equity_usd for pt in curve) / len(curve)
    total_traded = sum(tr.gross_notional for tr in trades)
    turnover = round(total_traded / max(avg_eq, 1.0), 4)
    total_costs = round(sum(tr.commission_usd + tr.slippage_usd for tr in trades), 2)

    wins = [r for r in daily_rets if r > 0]
    losses = [abs(r) for r in daily_rets if r < 0]
    win_rate = round(len(wins) / len(daily_rets), 4) if daily_rets else 0.0
    profit_factor = round(sum(wins) / sum(losses), 4) if losses and sum(losses) > 0 else None

    return StrategyPerformanceMetrics(
        strategy_id=strategy_id,
        start_date=curve[0].trade_date,
        end_date=curve[-1].trade_date,
        trading_days=len(curve),
        initial_capital_usd=round(initial_capital, 2),
        final_equity_usd=round(final_eq, 2),
        total_return=round(total_ret, 4),
        cagr=round(cagr, 4),
        annualized_volatility=round(ann_vol, 4),
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        information_ratio=info_ratio,
        benchmark_relative_return=bench_rel,
        max_drawdown=round(max_dd, 4),
        max_drawdown_duration_days=max_dur,
        turnover_ratio=turnover,
        total_transaction_costs_usd=total_costs,
        win_rate_daily=win_rate,
        profit_factor=profit_factor,
        rebalance_count=rebalance_count,
        trade_count=len(trades),
    )


def run_walk_forward_validation(
    securities: list[HistoricalSecurityData],
    *,  # keyword-only
    strategies: list[StrategyId] | None = None,
    config: ValidationConfig | None = None,
) -> ValidationLabReport:
    """Run strictly point-in-time walk-forward simulation across competing strategies."""
    cfg = config or ValidationConfig()
    strat_list: list[StrategyId] = list(
        strategies
        or [
            "passive_index",
            "equal_weight",
            "value_quality",
            "qvm_multifactor",
            "qvm_with_risk_gate",
            "full_ofnir",
        ]
    )
    if "passive_index" not in strat_list:
        strat_list = ["passive_index", *strat_list]

    bars_map = {s.ticker.upper(): s.price_bars for s in securities}
    all_dates, px_map = _price_lookup(bars_map)
    universe = sorted(s.ticker.upper() for s in securities)

    bias_disclosures: list[str] = []
    if not cfg.includes_delisted_securities:
        bias_disclosures.append(
            "SURVIVORSHIP BIAS DISCLOSURE: Simulation universe does not include full "
            "historical delisted securities; treat absolute returns as upper-bound estimates."
        )
    if len(universe) < 20:
        bias_disclosures.append(
            f"SMALL UNIVERSE DISCLOSURE: Only {len(universe)} securities evaluated; "
            "cross-sectional rank stability requires broader prospective validation."
        )
    bias_disclosures.append(
        "PROVISIONAL SIGNAL DISCLOSURE: Factor pillar weights are provisional heuristics; "
        "do not treat single-window outperformance as proven alpha."
    )

    if len(all_dates) <= cfg.min_history_bars + 2:
        return ValidationLabReport(
            as_of_start=all_dates[0] if all_dates else "",
            as_of_end=all_dates[-1] if all_dates else "",
            universe_tickers=universe,
            config=cfg,
            bias_disclosures=bias_disclosures,
            summary="Insufficient overlapping price history for walk-forward simulation.",
        )

    sim_dates = all_dates[cfg.min_history_bars :]
    results: dict[StrategyId, StrategyRunResult] = {}
    bench_daily_rets: list[float] | None = None

    for strat_id in strat_list:
        cash = cfg.initial_capital_usd
        shares_held: dict[str, float] = {}
        last_known_px: dict[str, float] = {}
        peak_eq = cfg.initial_capital_usd
        curve: list[EquityCurvePoint] = []
        trades: list[PaperTradeRecord] = []
        rebalance_count = 0
        cost_rate = (cfg.commission_bps + cfg.slippage_bps) / 10_000.0

        for idx, d in enumerate(sim_dates):
            for t in universe:
                if d in px_map.get(t, {}):
                    last_known_px[t] = px_map[t][d]

            # Rebalance on schedule using strictly PIT data <= d
            if idx % cfg.rebalance_every_n_days == 0:
                rebalance_count += 1
                target_w = _select_target_weights(strat_id, d, securities, cfg.top_k)
                eq_before = cash + sum(
                    qty * last_known_px.get(t, 0.0) for t, qty in shares_held.items()
                )
                # Execute sells first to free cash, then buys
                all_t = sorted(set(shares_held.keys()) | set(target_w.keys()))
                deltas: list[tuple[str, float, float]] = []
                for t in all_t:
                    px = last_known_px.get(t)
                    if px is None or px <= 0:
                        continue
                    cur_val = shares_held.get(t, 0.0) * px
                    tgt_val = target_w.get(t, 0.0) * eq_before
                    diff_val = tgt_val - cur_val
                    if abs(diff_val) >= 50.0:
                        deltas.append((t, diff_val, px))

                for t, diff_val, px in sorted(deltas, key=lambda x: x[1]):
                    if diff_val < 0:
                        sell_notional = min(abs(diff_val), shares_held.get(t, 0.0) * px)
                        sell_shares = sell_notional / px
                        comm = sell_notional * (cfg.commission_bps / 10_000.0)
                        slip = sell_notional * (cfg.slippage_bps / 10_000.0)
                        shares_held[t] = max(0.0, shares_held.get(t, 0.0) - sell_shares)
                        if shares_held[t] < 1e-6:
                            shares_held.pop(t, None)
                        cash += sell_notional - comm - slip
                        trades.append(
                            PaperTradeRecord(
                                portfolio_name=f"wf_{strat_id}",
                                strategy_id=strat_id,
                                trade_date=d,
                                ticker=t,
                                side="SELL",
                                shares=round(sell_shares, 6),
                                price=round(px, 4),
                                gross_notional=round(sell_notional, 2),
                                commission_usd=round(comm, 4),
                                slippage_usd=round(slip, 4),
                                rationale=f"Walk-forward rebalance ({strat_id})",
                            )
                        )
                for t, diff_val, px in sorted(deltas, key=lambda x: -x[1]):
                    if diff_val > 0 and cash > 0:
                        max_gross = cash / (1.0 + cost_rate)
                        buy_notional = min(diff_val, max_gross)
                        if buy_notional < 50.0:
                            continue
                        buy_shares = buy_notional / px
                        comm = buy_notional * (cfg.commission_bps / 10_000.0)
                        slip = buy_notional * (cfg.slippage_bps / 10_000.0)
                        shares_held[t] = shares_held.get(t, 0.0) + buy_shares
                        cash = max(0.0, cash - buy_notional - comm - slip)
                        trades.append(
                            PaperTradeRecord(
                                portfolio_name=f"wf_{strat_id}",
                                strategy_id=strat_id,
                                trade_date=d,
                                ticker=t,
                                side="BUY",
                                shares=round(buy_shares, 6),
                                price=round(px, 4),
                                gross_notional=round(buy_notional, 2),
                                commission_usd=round(comm, 4),
                                slippage_usd=round(slip, 4),
                                rationale=f"Walk-forward rebalance ({strat_id})",
                            )
                        )

            eq_val = sum(qty * last_known_px.get(t, 0.0) for t, qty in shares_held.items())
            total_eq = cash + eq_val
            if total_eq > peak_eq:
                peak_eq = total_eq
            dd = (total_eq / peak_eq) - 1.0 if peak_eq > 0 else 0.0
            curve.append(
                EquityCurvePoint(
                    trade_date=d,
                    equity_usd=round(total_eq, 2),
                    cumulative_return=round((total_eq / cfg.initial_capital_usd) - 1.0, 4),
                    drawdown=round(dd, 4),
                )
            )

        if strat_id == "passive_index":
            bench_daily_rets = [
                (curve[i].equity_usd / curve[i - 1].equity_usd) - 1.0
                for i in range(1, len(curve))
                if curve[i - 1].equity_usd > 0
            ]

        metrics = _compute_strategy_metrics(
            strategy_id=strat_id,
            initial_capital=cfg.initial_capital_usd,
            curve=curve,
            trades=trades,
            rebalance_count=rebalance_count,
            risk_free_rate=cfg.risk_free_rate,
            benchmark_daily_returns=None if strat_id == "passive_index" else bench_daily_rets,
        )
        results[strat_id] = StrategyRunResult(metrics=metrics, equity_curve=curve, trades=trades)

    def _lb_key(sid: StrategyId) -> tuple[float, float, str]:
        sr = results[sid].metrics.sharpe_ratio
        return (-(sr if sr is not None else -999.0), -results[sid].metrics.total_return, sid)

    leaderboard = sorted(results.keys(), key=_lb_key)
    top_sid = leaderboard[0]
    summary = (
        f"Evaluated {len(results)} strategies across {len(universe)} tickers "
        f"({sim_dates[0]} to {sim_dates[-1]}). Top Sharpe: {top_sid} "
        f"(Sharpe={results[top_sid].metrics.sharpe_ratio}, "
        f"Total Return={results[top_sid].metrics.total_return:.1%}, "
        f"MaxDD={results[top_sid].metrics.max_drawdown:.1%})."
    )
    return ValidationLabReport(
        as_of_start=sim_dates[0],
        as_of_end=sim_dates[-1],
        universe_tickers=universe,
        config=cfg,
        strategy_results=results,
        bias_disclosures=bias_disclosures,
        leaderboard_by_sharpe=leaderboard,
        summary=summary,
    )


def build_experiment_records(
    report: ValidationLabReport,
) -> list[ValidationExperimentRecord]:
    """Convert a ValidationLabReport into versioned experiment ledger records."""
    records: list[ValidationExperimentRecord] = []
    for strat_id, run in report.strategy_results.items():
        records.append(
            ValidationExperimentRecord(
                strategy_id=strat_id,
                strategy_version=run.metrics.strategy_version,
                as_of_start=report.as_of_start,
                as_of_end=report.as_of_end,
                universe_tickers=report.universe_tickers,
                parameters=report.config.model_dump(),
                metrics=run.metrics.model_dump(),
                bias_disclosures=report.bias_disclosures,
                status="provisional",
                notes=report.summary,
            )
        )
    return records


def execute_paper_portfolio_rebalance(
    *,  # keyword-only
    portfolio_name: str,
    strategy_id: str,
    as_of_date: str,
    target_weights: dict[str, float],
    prices: dict[str, float],
    previous_snapshot: PaperPortfolioSnapshot | None = None,
    initial_capital_usd: float = 100_000.0,
    commission_bps: float = 2.0,
    slippage_bps: float = 8.0,
) -> tuple[PaperPortfolioSnapshot, list[PaperTradeRecord]]:
    """Step a prospective paper portfolio forward one rebalance with exact cash/cost accounting."""
    cash = previous_snapshot.cash_usd if previous_snapshot else initial_capital_usd
    holdings = dict(previous_snapshot.holdings) if previous_snapshot else {}
    cost_rate = (commission_bps + slippage_bps) / 10_000.0

    eq_before = cash + sum(qty * prices.get(t, 0.0) for t, qty in holdings.items())
    trades: list[PaperTradeRecord] = []
    all_t = sorted(set(holdings.keys()) | set(target_weights.keys()))

    deltas: list[tuple[str, float, float]] = []
    for t in all_t:
        px = prices.get(t)
        if px is None or px <= 0:
            continue
        cur_val = holdings.get(t, 0.0) * px
        tgt_val = max(0.0, target_weights.get(t, 0.0)) * eq_before
        diff_val = tgt_val - cur_val
        if abs(diff_val) >= 25.0:
            deltas.append((t, diff_val, px))

    for t, diff_val, px in sorted(deltas, key=lambda x: x[1]):
        if diff_val < 0:
            gross = min(abs(diff_val), holdings.get(t, 0.0) * px)
            qty = gross / px
            comm = gross * (commission_bps / 10_000.0)
            slip = gross * (slippage_bps / 10_000.0)
            holdings[t] = round(max(0.0, holdings.get(t, 0.0) - qty), 6)
            if holdings[t] < 1e-6:
                holdings.pop(t, None)
            cash += gross - comm - slip
            trades.append(
                PaperTradeRecord(
                    portfolio_name=portfolio_name,
                    strategy_id=strategy_id,
                    trade_date=as_of_date,
                    ticker=t,
                    side="SELL",
                    shares=round(qty, 6),
                    price=round(px, 4),
                    gross_notional=round(gross, 2),
                    commission_usd=round(comm, 4),
                    slippage_usd=round(slip, 4),
                    rationale="Prospective paper portfolio rebalance",
                )
            )

    for t, diff_val, px in sorted(deltas, key=lambda x: -x[1]):
        if diff_val > 0 and cash > 0:
            max_gross = cash / (1.0 + cost_rate)
            gross = min(diff_val, max_gross)
            if gross < 25.0:
                continue
            qty = gross / px
            comm = gross * (commission_bps / 10_000.0)
            slip = gross * (slippage_bps / 10_000.0)
            holdings[t] = round(holdings.get(t, 0.0) + qty, 6)
            cash = max(0.0, cash - gross - comm - slip)
            trades.append(
                PaperTradeRecord(
                    portfolio_name=portfolio_name,
                    strategy_id=strategy_id,
                    trade_date=as_of_date,
                    ticker=t,
                    side="BUY",
                    shares=round(qty, 6),
                    price=round(px, 4),
                    gross_notional=round(gross, 2),
                    commission_usd=round(comm, 4),
                    slippage_usd=round(slip, 4),
                    rationale="Prospective paper portfolio rebalance",
                )
            )

    eq_after = sum(qty * prices.get(t, 0.0) for t, qty in holdings.items())
    total_after = cash + eq_after
    cum_ret = (total_after / initial_capital_usd) - 1.0 if initial_capital_usd > 0 else 0.0
    prev_dd = previous_snapshot.max_drawdown if previous_snapshot else 0.0
    prev_total = previous_snapshot.total_value_usd if previous_snapshot else initial_capital_usd
    peak_est = max(initial_capital_usd, prev_total, total_after)
    cur_dd = (total_after / peak_est) - 1.0 if peak_est > 0 else 0.0
    snapshot = PaperPortfolioSnapshot(
        portfolio_name=portfolio_name,
        strategy_id=strategy_id,
        as_of_date=as_of_date,
        cash_usd=round(cash, 2),
        equity_value_usd=round(eq_after, 2),
        total_value_usd=round(total_after, 2),
        holdings=holdings,
        cumulative_return=round(cum_ret, 4),
        max_drawdown=round(min(prev_dd, cur_dd), 4),
    )
    return snapshot, trades
