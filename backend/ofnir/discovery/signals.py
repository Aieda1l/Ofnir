"""Pure-Python evidence-backed investment signal calculation and archetype detectors."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field

from ofnir.quant.fundamentals import FINANCIAL_MODELS, QuantMetricsReport
from ofnir.quant.valuation import ValuationReport
from ofnir.risk.gate import RiskGateResult, RiskGateStatus
from ofnir.storage.models import SecurityMasterRecord

SIGNAL_MODEL_VERSION = "provisional-qvm-v0.1"

ArchetypeTag = Literal[
    "undervalued_compounder",
    "potential_value_trap",
    "quality_deterioration",
    "valuation_dislocation",
    "catalyst_insider_cluster",
    "high_quality_expensive",
    "risk_veto_excluded",
]

ResearchPriorityTier = Literal[
    "priority_1_deep_dive",
    "priority_2_monitor",
    "priority_3_watchlist",
    "excluded_risk_veto",
    "excluded_ineligible",
]


class EligibilityConfig(BaseModel):
    """Deterministic universe eligibility and liquidity filter thresholds."""

    min_price_usd: float = Field(default=2.0, ge=0.0)
    min_avg_daily_dollar_volume_20d: float = Field(default=500_000.0, ge=0.0)
    min_data_completeness: float = Field(default=0.55, ge=0.0, le=1.0)
    require_active_status: bool = True


class EligibilityResult(BaseModel):
    """Result of eligibility and liquidity checks for a candidate security."""

    eligible: bool
    exclusion_reasons: list[str] = Field(default_factory=list)


class SignalPillarScores(BaseModel):
    """Transparent 0-100 pillar scores plus coverage and missing-input disclosure."""

    quality_score: float | None = None
    valuation_score: float | None = None
    momentum_score: float | None = None
    capital_allocation_score: float | None = None
    pillar_coverage: float = Field(default=0.0, ge=0.0, le=1.0)
    missing_signals: list[str] = Field(default_factory=list)


class ArchetypeDetection(BaseModel):
    """Explicit deterministic pattern flags with concrete supporting evidence."""

    tags: list[ArchetypeTag] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)


def evaluate_eligibility(
    quant: QuantMetricsReport,
    security_master: SecurityMasterRecord | None = None,
    config: EligibilityConfig | None = None,
) -> EligibilityResult:
    """Check liquidity, active listing status, and minimum data completeness."""
    cfg = config or EligibilityConfig()
    reasons: list[str] = []

    if (
        cfg.require_active_status
        and security_master is not None
        and security_master.status != "active"
    ):
        reasons.append(f"Security status is '{security_master.status}' (not active).")

    if quant.reporting_basis == "INSUFFICIENT":
        reasons.append("Reporting basis is INSUFFICIENT (missing core financial statements).")

    if quant.data_completeness < cfg.min_data_completeness:
        reasons.append(
            f"Data completeness {quant.data_completeness:.0%} is below "
            f"minimum {cfg.min_data_completeness:.0%}."
        )

    if quant.current_price is None or quant.current_price < cfg.min_price_usd:
        px_str = "missing" if quant.current_price is None else f"${quant.current_price:.2f}"
        reasons.append(f"Price ({px_str}) is below minimum ${cfg.min_price_usd:.2f}.")

    adv = quant.momentum.avg_daily_dollar_volume_20d
    if adv is None or adv < cfg.min_avg_daily_dollar_volume_20d:
        adv_str = "missing" if adv is None else f"${adv:,.0f}"
        reasons.append(
            f"20d average daily dollar volume ({adv_str}) is below "
            f"${cfg.min_avg_daily_dollar_volume_20d:,.0f}."
        )

    return EligibilityResult(eligible=len(reasons) == 0, exclusion_reasons=reasons)


def percentile_rank(
    value: float | None,
    population: list[float],
    *,  # keyword-only
    higher_is_better: bool = True,
) -> float | None:
    """Compute deterministic 0-100 cross-sectional percentile rank using mid-rank for ties."""
    if value is None or not math.isfinite(value):
        return None
    clean = [x for x in population if math.isfinite(x)]
    if not clean:
        return None
    if len(clean) == 1:
        return 50.0
    less = sum(1 for x in clean if x < value)
    equal = sum(1 for x in clean if x == value)
    rank = (less + 0.5 * (equal - 1)) / (len(clean) - 1)
    pct = max(0.0, min(1.0, rank)) * 100.0
    return round(pct if higher_is_better else (100.0 - pct), 2)


def blended_cross_sectional_rank(
    value: float | None,
    universe_values: list[float],
    sector_values: list[float],
    *,  # keyword-only
    higher_is_better: bool = True,
) -> float | None:
    """Blend 50% sector-relative and 50% universe rank when at least 2 sector peers exist."""
    u_rank = percentile_rank(value, universe_values, higher_is_better=higher_is_better)
    if u_rank is None:
        return None
    clean_sector = [x for x in sector_values if math.isfinite(x)]
    if len(clean_sector) >= 2:
        s_rank = percentile_rank(value, clean_sector, higher_is_better=higher_is_better)
        if s_rank is not None:
            return round(0.5 * u_rank + 0.5 * s_rank, 2)
    return u_rank


def extract_raw_factor_map(
    quant: QuantMetricsReport,
    valuation: ValuationReport,
) -> dict[str, float | None]:
    """Extract business-model-aware raw factor values without fabricating missing data."""
    is_financial = quant.business_model in FINANCIAL_MODELS
    is_reit = quant.business_model == "reit"

    # Quality return on capital adapts by business model
    primary_return_metric = quant.roe if is_financial else quant.roic
    if is_reit and quant.ffo is not None and quant.total_assets and quant.total_assets > 0:
        primary_return_metric = quant.ffo / quant.total_assets

    # Valuation yield adapts by business model
    if is_financial:
        primary_yield = quant.earnings_yield
    elif is_reit and quant.price_to_ffo is not None and quant.price_to_ffo > 0:
        primary_yield = 1.0 / quant.price_to_ffo
    else:
        primary_yield = (
            quant.sbc_adj_fcf_yield if quant.sbc_adj_fcf_yield is not None else quant.fcf_yield
        )

    ev_ebit_clean = (
        quant.ev_to_ebit if (quant.ev_to_ebit is not None and quant.ev_to_ebit > 0) else None
    )
    pb_clean = quant.pb_ratio if (quant.pb_ratio is not None and quant.pb_ratio > 0) else None
    insider_net_signal = float(
        quant.insider_activity.open_market_buy_count - quant.insider_activity.open_market_sell_count
    )
    if quant.insider_activity.distinct_officer_buyers >= 2:
        insider_net_signal += 1.0

    return {
        # Quality pillar
        "primary_return_on_capital": primary_return_metric,
        "incremental_roic_3y": quant.incremental_roic_3y,
        "gross_profitability": quant.gross_profitability,
        "piotroski_f": (
            float(quant.forensics.piotroski_f_score)
            if quant.forensics.piotroski_f_score is not None
            else None
        ),
        "fcf_to_net_income": quant.forensics.fcf_to_net_income,
        "sloan_accruals": quant.forensics.sloan_accruals_ratio,
        "balance_sheet_strength": (
            quant.equity_to_assets if is_financial else quant.forensics.altman_z_score
        ),
        # Valuation pillar
        "primary_cash_yield": primary_yield,
        "earnings_yield": quant.earnings_yield,
        "ev_to_ebit": None if is_financial else ev_ebit_clean,
        "pb_ratio": pb_clean if is_financial else None,
        "margin_of_safety": valuation.margin_of_safety_base,
        "reverse_dcf_gap": valuation.reverse_dcf.expectations_gap,
        # Momentum & fundamental inflection pillar
        "momentum_12_1m": quant.momentum.momentum_12_1m,
        "momentum_6m": quant.momentum.momentum_6m,
        "price_vs_200d_sma": quant.momentum.price_vs_200d_sma,
        "revenue_growth_1y": quant.revenue_growth_1y,
        "operating_margin_delta_3y": quant.operating_margin_delta_3y,
        "max_drawdown_1y": quant.momentum.max_drawdown_1y,
        # Capital allocation pillar
        "share_dilution_1y": quant.share_dilution_1y,
        "share_dilution_3y_cagr": quant.share_dilution_3y_cagr,
        "sbc_to_revenue": quant.sbc_to_revenue,
        "shareholder_yield": quant.shareholder_yield,
        "insider_net_signal": insider_net_signal,
    }


PILLAR_FACTOR_SPECS: dict[str, list[tuple[str, bool]]] = {
    "quality": [
        ("primary_return_on_capital", True),
        ("incremental_roic_3y", True),
        ("gross_profitability", True),
        ("piotroski_f", True),
        ("fcf_to_net_income", True),
        ("sloan_accruals", False),
        ("balance_sheet_strength", True),
    ],
    "valuation": [
        ("primary_cash_yield", True),
        ("earnings_yield", True),
        ("ev_to_ebit", False),
        ("pb_ratio", False),
        ("margin_of_safety", True),
        ("reverse_dcf_gap", False),
    ],
    "momentum": [
        ("momentum_12_1m", True),
        ("momentum_6m", True),
        ("price_vs_200d_sma", True),
        ("revenue_growth_1y", True),
        ("operating_margin_delta_3y", True),
        ("max_drawdown_1y", True),
    ],
    "capital_allocation": [
        ("share_dilution_1y", False),
        ("share_dilution_3y_cagr", False),
        ("sbc_to_revenue", False),
        ("shareholder_yield", True),
        ("insider_net_signal", True),
    ],
}

# Explicitly provisional horizon weights (subject to Phase C walk-forward validation)
PROVISIONAL_MEDIUM_TERM_WEIGHTS: dict[str, float] = {
    "valuation": 0.30,
    "momentum": 0.35,
    "quality": 0.20,
    "capital_allocation": 0.15,
}

PROVISIONAL_LONG_TERM_WEIGHTS: dict[str, float] = {
    "quality": 0.40,
    "valuation": 0.30,
    "capital_allocation": 0.20,
    "momentum": 0.10,
}


def compute_composite_score(
    pillars: SignalPillarScores,
    weights: dict[str, float],
    risk_status: RiskGateStatus,
) -> float | None:
    """Compute weighted composite score with deterministic risk-gate penalties."""
    mapping = {
        "quality": pillars.quality_score,
        "valuation": pillars.valuation_score,
        "momentum": pillars.momentum_score,
        "capital_allocation": pillars.capital_allocation_score,
    }
    weighted_sum = 0.0
    weight_total = 0.0
    for name, weight in weights.items():
        val = mapping[name]
        if val is not None:
            weighted_sum += val * weight
            weight_total += weight
    if weight_total <= 0:
        return None
    base_score = weighted_sum / weight_total

    if risk_status == "VETO":
        # Hard Risk Gate VETO strictly caps opportunity score so it can never rank highly
        return round(min(15.0, base_score * 0.20), 2)
    if risk_status == "INSUFFICIENT_DATA":
        return round(min(45.0, base_score * 0.65), 2)
    if risk_status == "CAUTION":
        return round(base_score * 0.85, 2)
    return round(base_score, 2)


def detect_archetypes(
    quant: QuantMetricsReport,
    valuation: ValuationReport,
    risk_gate: RiskGateResult,
) -> ArchetypeDetection:
    """Detect compounders, value traps, deterioration, dislocations, and insider clusters."""
    tags: list[ArchetypeTag] = []
    evidence: list[str] = []
    is_financial = quant.business_model in FINANCIAL_MODELS

    if risk_gate.status == "VETO":
        tags.append("risk_veto_excluded")
        evidence.append(
            f"Hard Risk Gate triggered VETO ({risk_gate.veto_count} veto flag(s)); "
            "excluded from actionable opportunities."
        )

    # 1. Undervalued Compounder
    strong_return = (
        (quant.roe is not None and quant.roe >= 0.12)
        if is_financial
        else (quant.roic is not None and quant.roic >= 0.15)
    )
    growing = quant.revenue_cagr_3y is not None and quant.revenue_cagr_3y >= 0.04
    attractively_priced = (
        (valuation.margin_of_safety_base is not None and valuation.margin_of_safety_base >= 0.10)
        or (
            quant.fcf_yield is not None
            and quant.fcf_yield >= 0.06
            and valuation.valuation_tier != "expensive"
        )
        or (
            valuation.reverse_dcf.expectations_gap is not None
            and valuation.reverse_dcf.expectations_gap <= -0.05
        )
    )
    if (
        risk_gate.status != "VETO"
        and strong_return
        and growing
        and attractively_priced
        and quant.consecutive_negative_fcf_years == 0
    ):
        tags.append("undervalued_compounder")
        evidence.append(
            f"High return on capital with {quant.revenue_cagr_3y:.1%} 3y revenue CAGR "
            f"at {valuation.valuation_tier} valuation "
            f"(MoS={valuation.margin_of_safety_base:.1%})."
            if valuation.margin_of_safety_base is not None and quant.revenue_cagr_3y is not None
            else "High return on capital with durable growth at attractive valuation."
        )

    # 2. High-Quality Business Priced Expensively (explicit separation of business vs stock)
    if (
        risk_gate.status != "VETO"
        and valuation.business_quality_tier == "high"
        and valuation.valuation_tier == "expensive"
    ):
        tags.append("high_quality_expensive")
        evidence.append(
            "High-quality franchise currently priced above conservative intrinsic value range."
        )

    # 3. Potential Value Trap: optically cheap earnings/book multiple + deteriorating fundamentals
    optically_cheap = (
        (quant.earnings_yield is not None and quant.earnings_yield >= 0.06)
        or (quant.pe_ratio is not None and 0.0 < quant.pe_ratio <= 16.0)
        or (quant.pb_ratio is not None and 0.0 < quant.pb_ratio <= 1.2)
    )
    trap_signals: list[str] = []
    if quant.revenue_growth_1y is not None and quant.revenue_growth_1y <= -0.04:
        trap_signals.append(f"1y revenue contraction ({quant.revenue_growth_1y:.1%})")
    if quant.revenue_cagr_3y is not None and quant.revenue_cagr_3y <= -0.03:
        trap_signals.append(f"3y revenue CAGR contraction ({quant.revenue_cagr_3y:.1%})")
    if quant.forensics.piotroski_f_score is not None and quant.forensics.piotroski_f_score <= 4:
        trap_signals.append(f"weak Piotroski F-score ({quant.forensics.piotroski_f_score}/9)")
    if (
        quant.forensics.fcf_to_net_income is not None
        and quant.forensics.fcf_to_net_income < 0.50
        and not is_financial
    ):
        trap_signals.append(
            f"poor cash conversion (FCF/NI={quant.forensics.fcf_to_net_income:.2f}x)"
        )
    if quant.momentum.momentum_12_1m is not None and quant.momentum.momentum_12_1m <= -0.15:
        trap_signals.append(f"severe negative momentum ({quant.momentum.momentum_12_1m:.1%})")
    if (
        quant.net_debt_to_ebitda is not None
        and quant.net_debt_to_ebitda >= 3.5
        and not is_financial
    ):
        trap_signals.append(f"elevated leverage (ND/EBITDA={quant.net_debt_to_ebitda:.1f}x)")

    if optically_cheap and len(trap_signals) >= 2:
        tags.append("potential_value_trap")
        evidence.append(
            "Optically low earnings/book valuation paired with fundamental deterioration: "
            + ", ".join(trap_signals[:4])
            + "."
        )

    # 4. Quality Deterioration
    deterioration_signals: list[str] = []
    if quant.revenue_growth_1y is not None and quant.revenue_growth_1y <= -0.05:
        deterioration_signals.append(f"revenue down {quant.revenue_growth_1y:.1%} YoY")
    if quant.operating_margin_delta_3y is not None and quant.operating_margin_delta_3y <= -0.02:
        deterioration_signals.append(
            f"3y operating margin compression ({quant.operating_margin_delta_3y:.1%})"
        )
    if quant.consecutive_negative_fcf_years >= 2:
        deterioration_signals.append(
            f"{quant.consecutive_negative_fcf_years} consecutive negative FCF years"
        )
    if quant.forensics.piotroski_f_score is not None and quant.forensics.piotroski_f_score <= 3:
        deterioration_signals.append(f"Piotroski F-score {quant.forensics.piotroski_f_score}/9")
    if quant.forensics.altman_zone == "distress":
        deterioration_signals.append("Altman Z-score in distress zone")
    if quant.forensics.beneish_manipulation_flag:
        deterioration_signals.append("elevated Beneish M-score")

    if len(deterioration_signals) >= 2:
        tags.append("quality_deterioration")
        evidence.append("Quality deterioration detected: " + ", ".join(deterioration_signals) + ".")

    # 5. Valuation Dislocation
    if (
        risk_gate.status != "VETO"
        and valuation.business_quality_tier in ("high", "moderate")
        and (
            (
                valuation.reverse_dcf.expectations_gap is not None
                and valuation.reverse_dcf.expectations_gap <= -0.05
            )
            or (
                valuation.margin_of_safety_base is not None
                and valuation.margin_of_safety_base >= 0.20
            )
        )
    ):
        tags.append("valuation_dislocation")
        evidence.append(
            "Market-implied expectations sit well below historical business fundamentals."
        )

    # 6. Insider Cluster Buying Catalyst
    if (
        quant.insider_activity.distinct_officer_buyers >= 2
        and quant.insider_activity.net_insider_value_usd > 0
    ):
        tags.append("catalyst_insider_cluster")
        evidence.append(
            f"{quant.insider_activity.distinct_officer_buyers} distinct officers made "
            f"open-market purchases (net ${quant.insider_activity.net_insider_value_usd:,.0f})."
        )

    return ArchetypeDetection(tags=tags, evidence=evidence)


def classify_research_priority(
    *,  # keyword-only
    eligible: bool,
    risk_status: RiskGateStatus,
    medium_term_score: float | None,
    long_term_score: float | None,
    archetypes: ArchetypeDetection,
) -> tuple[float, ResearchPriorityTier]:
    """Assign deterministic AI-research prioritization score and tier."""
    if risk_status == "VETO":
        return 0.0, "excluded_risk_veto"
    if not eligible:
        return 5.0, "excluded_ineligible"

    scores = [s for s in (medium_term_score, long_term_score) if s is not None]
    base = max(scores) * 0.65 + (sum(scores) / len(scores)) * 0.35 if scores else 25.0

    bonus = 0.0
    if "undervalued_compounder" in archetypes.tags:
        bonus += 10.0
    if "valuation_dislocation" in archetypes.tags:
        bonus += 6.0
    if "catalyst_insider_cluster" in archetypes.tags:
        bonus += 5.0
    if "potential_value_trap" in archetypes.tags:
        bonus -= 18.0
    if "quality_deterioration" in archetypes.tags:
        bonus -= 15.0

    priority_score = round(max(0.0, min(100.0, base + bonus)), 2)
    if priority_score >= 65.0 and risk_status == "CLEAR":
        return priority_score, "priority_1_deep_dive"
    if priority_score >= 48.0:
        return priority_score, "priority_2_monitor"
    return priority_score, "priority_3_watchlist"
