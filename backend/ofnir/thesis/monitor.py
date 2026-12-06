"""Pure-Python falsifiable thesis monitoring, KPI verification, and Brier calibration."""

from __future__ import annotations

import math
from typing import Any, Literal

from pydantic import BaseModel, Field

from ofnir.quant.fundamentals import QuantMetricsReport
from ofnir.quant.valuation import ValuationReport
from ofnir.risk.gate import RiskGateResult
from ofnir.storage.models import (
    CatalystOutcomeRecord,
    FilingMetadata,
    ThesisCheckpoint,
    ThesisCheckpointCreate,
    ThesisStance,
)

ThesisImpactStatus = Literal[
    "strengthened",
    "unchanged",
    "weakened",
    "overvalued_thesis_intact",
    "invalidated",
]


class KpiEvaluation(BaseModel):
    """Deterministic evaluation of one falsifiable operational KPI."""

    name: str
    metric_key: str | None = None
    operator: str = ">="
    target_value: float | None = None
    actual_value: float | None = None
    status: Literal["met", "missed", "unmeasurable"] = "unmeasurable"
    detail: str = ""


class ThesisHealthReport(BaseModel):
    """Point-in-time thesis monitoring verdict distinguishing price noise from fundamentals."""

    ticker: str
    checkpoint_id: str
    checkpoint_version: int
    original_stance: ThesisStance
    impact_status: ThesisImpactStatus
    recommended_stance: ThesisStance
    price_at_checkpoint: float | None = None
    current_price: float | None = None
    price_change_since_checkpoint: float | None = None
    fundamental_deterioration_detected: bool = False
    price_volatility_only: bool = False
    thesis_intact_but_expensive: bool = False
    kpi_evaluations: list[KpiEvaluation] = Field(default_factory=list)
    triggered_invalidations: list[str] = Field(default_factory=list)
    material_events_reviewed: list[str] = Field(default_factory=list)
    rationale: str = ""


class CalibrationBucket(BaseModel):
    """Probability calibration bin comparing mean forecast vs. realized frequency."""

    bucket_label: str
    count: int
    mean_predicted_prob: float
    observed_frequency: float


class CalibrationReport(BaseModel):
    """Brier-score forecast calibration summary across resolved catalyst predictions."""

    sample_count: int = 0
    brier_score: float | None = None
    skill_score_vs_climatology: float | None = None
    base_rate: float | None = None
    mean_predicted_prob: float | None = None
    calibration_bias: float | None = None
    buckets: list[CalibrationBucket] = Field(default_factory=list)


def build_thesis_checkpoint_payload(
    *,  # keyword-only
    ticker: str,
    stance: ThesisStance,
    quant: QuantMetricsReport,
    valuation: ValuationReport,
    conviction_notes: str,
    kpis: list[dict[str, Any]],
    invalidation_triggers: list[str],
    catalysts: list[dict[str, Any]],
    horizon: Literal["medium_term", "long_term"] = "long_term",
    supporting_evidence: list[str] | None = None,
    contradictory_evidence: list[str] | None = None,
    run_id: str | None = None,
    parent_checkpoint: ThesisCheckpoint | None = None,
) -> ThesisCheckpointCreate:
    """Construct a version-linked, immutable ThesisCheckpointCreate with valuation snapshot."""
    if not invalidation_triggers:
        raise ValueError("A falsifiable thesis must specify at least one invalidation trigger.")
    for cat in catalysts:
        prob = cat.get("probability")
        if prob is not None and not (0.0 <= float(prob) <= 1.0):
            raise ValueError(f"Catalyst probability must be in [0, 1], got {prob!r}.")

    exp_cagr = None
    target_horizon = "12m" if horizon == "medium_term" else "3y"
    for scen in valuation.scenarios:
        if scen.horizon == target_horizon and scen.expected_cagr is not None:
            exp_cagr = scen.expected_cagr
            break

    conf_band = (
        "high"
        if valuation.uncertainty_band == "narrow"
        else ("medium" if valuation.uncertainty_band == "moderate" else "low")
    )

    snapshot = {
        "price_at_checkpoint": quant.current_price,
        "fair_value_low": valuation.fair_value_low,
        "fair_value_base": valuation.fair_value_base,
        "fair_value_high": valuation.fair_value_high,
        "margin_of_safety_base": valuation.margin_of_safety_base,
        "implied_fcf_growth_5y": valuation.reverse_dcf.implied_fcf_growth_5y,
        "roic": quant.roic,
        "revenue_growth_1y": quant.revenue_growth_1y,
        "operating_margin": quant.operating_margin,
        "piotroski_f_score": quant.forensics.piotroski_f_score,
        "as_of_date": quant.as_of_date,
    }

    return ThesisCheckpointCreate(
        ticker=ticker.upper(),
        run_id=run_id,
        stance=stance,
        conviction_notes=conviction_notes,
        kpis=kpis,
        invalidation_triggers=invalidation_triggers,
        catalysts=catalysts,
        valuation_snapshot=snapshot,
        horizon=horizon,
        expected_annual_return=exp_cagr,
        confidence_band=conf_band,
        supporting_evidence=list(supporting_evidence or []),
        contradictory_evidence=list(contradictory_evidence or []),
        parent_checkpoint_id=parent_checkpoint.id if parent_checkpoint else None,
    )


def _lookup_quant_metric(quant: QuantMetricsReport, metric_key: str) -> float | None:
    if hasattr(quant, metric_key):
        val = getattr(quant, metric_key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
            return float(val)
    if hasattr(quant.forensics, metric_key):
        val = getattr(quant.forensics, metric_key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
            return float(val)
    if hasattr(quant.momentum, metric_key):
        val = getattr(quant.momentum, metric_key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
            return float(val)
    return None


def _compare(actual: float, operator: str, target: float) -> bool:
    if operator == ">=":
        return actual >= target
    if operator == ">":
        return actual > target
    if operator == "<=":
        return actual <= target
    if operator == "<":
        return actual < target
    return actual >= target


def evaluate_thesis_health(
    checkpoint: ThesisCheckpoint,
    quant: QuantMetricsReport,
    valuation: ValuationReport,
    risk_gate: RiskGateResult,
    *,  # keyword-only
    recent_filings: list[FilingMetadata] | None = None,
) -> ThesisHealthReport:
    """Compare a persisted thesis checkpoint against latest fundamentals, risk, and filings."""
    snap = checkpoint.valuation_snapshot or {}
    orig_price = snap.get("price_at_checkpoint")
    orig_price_f = float(orig_price) if isinstance(orig_price, (int, float)) else None
    cur_price = quant.current_price
    price_chg = (
        round((cur_price / orig_price_f) - 1.0, 4)
        if cur_price is not None and orig_price_f is not None and orig_price_f > 0
        else None
    )

    # 1. Evaluate falsifiable KPIs deterministically
    kpi_evals: list[KpiEvaluation] = []
    missed_kpis = 0
    met_kpis = 0
    for kpi in checkpoint.kpis:
        name = str(kpi.get("name") or kpi.get("metric") or "KPI")
        metric_key = kpi.get("metric_key") or kpi.get("metric")
        operator = str(kpi.get("operator", ">="))
        target_raw = kpi.get("target") if "target" in kpi else kpi.get("target_value")
        target_val = float(target_raw) if isinstance(target_raw, (int, float)) else None
        actual_val = (
            _lookup_quant_metric(quant, str(metric_key)) if metric_key is not None else None
        )
        if actual_val is not None and target_val is not None:
            passed = _compare(actual_val, operator, target_val)
            if passed:
                met_kpis += 1
            else:
                missed_kpis += 1
            kpi_evals.append(
                KpiEvaluation(
                    name=name,
                    metric_key=str(metric_key),
                    operator=operator,
                    target_value=target_val,
                    actual_value=round(actual_val, 4),
                    status="met" if passed else "missed",
                    detail=f"Actual {actual_val:.4f} {operator} target {target_val:.4f}.",
                )
            )
        else:
            kpi_evals.append(
                KpiEvaluation(
                    name=name,
                    metric_key=str(metric_key) if metric_key is not None else None,
                    operator=operator,
                    target_value=target_val,
                    actual_value=actual_val,
                    status="unmeasurable",
                    detail="Metric or numeric target unavailable for deterministic verification.",
                )
            )

    # 2. Check material filings since checkpoint date
    ckpt_date = checkpoint.created_at.date().isoformat()
    material_events: list[str] = []
    for filing in recent_filings or []:
        if filing.filed_at >= ckpt_date and filing.form_type in (
            "8-K",
            "8-K/A",
            "10-K",
            "10-K/A",
            "10-Q",
            "10-Q/A",
            "SC 13D",
        ):
            desc = f"{filing.form_type} filed {filing.filed_at}"
            if filing.description:
                desc += f" ({filing.description})"
            material_events.append(desc)

    # 3. Check invalidation and fundamental deterioration signals
    triggered_invalidations: list[str] = []
    if risk_gate.status == "VETO":
        triggered_invalidations.append(f"Hard Risk Gate VETO triggered ({risk_gate.summary}).")

    orig_roic = snap.get("roic")
    orig_margin = snap.get("operating_margin")
    roic_dropped = (
        isinstance(orig_roic, (int, float))
        and quant.roic is not None
        and (quant.roic - float(orig_roic)) <= -0.05
    )
    margin_dropped = (
        isinstance(orig_margin, (int, float))
        and quant.operating_margin is not None
        and (quant.operating_margin - float(orig_margin)) <= -0.04
    )
    rev_contracting = quant.revenue_growth_1y is not None and quant.revenue_growth_1y <= -0.05

    if roic_dropped:
        triggered_invalidations.append("ROIC declined by >= 500 bps since thesis checkpoint.")
    if margin_dropped:
        triggered_invalidations.append(
            "Operating margin compressed by >= 400 bps since thesis checkpoint."
        )
    if rev_contracting:
        triggered_invalidations.append(f"Revenue contracted {quant.revenue_growth_1y:.1%} YoY.")

    fundamental_deterioration = (
        risk_gate.status == "VETO"
        or missed_kpis >= 2
        or roic_dropped
        or margin_dropped
        or rev_contracting
    )

    # 4. Classify thesis impact (separating price noise vs. deterioration vs. valuation excess)
    price_volatility_only = False
    thesis_intact_but_expensive = False

    if risk_gate.status == "VETO" or (missed_kpis >= 2 and (roic_dropped or rev_contracting)):
        impact: ThesisImpactStatus = "invalidated"
        rec_stance: ThesisStance = "Exit" if checkpoint.stance in ("Buy", "Hold") else "Avoid"
        rationale = (
            "Core thesis invalidated by hard risk gate VETO or multi-metric fundamental breakdown."
        )
    elif fundamental_deterioration or missed_kpis >= 1:
        impact = "weakened"
        rec_stance = "Reduce" if checkpoint.stance in ("Buy", "Hold") else "Watch"
        rationale = (
            "Fundamental KPIs or profitability weakened relative to thesis assumptions; "
            "reassess position size."
        )
    elif valuation.valuation_tier == "expensive" and (
        valuation.margin_of_safety_base is not None and valuation.margin_of_safety_base <= -0.25
    ):
        impact = "overvalued_thesis_intact"
        thesis_intact_but_expensive = True
        rec_stance = "Reduce" if checkpoint.stance in ("Buy", "Hold") else "Watch"
        rationale = (
            "Underlying business thesis remains intact, but market price materially exceeds "
            "conservative intrinsic value range."
        )
    elif (
        price_chg is not None
        and price_chg <= -0.12
        and not fundamental_deterioration
        and risk_gate.status == "CLEAR"
    ):
        price_volatility_only = True
        impact = "strengthened" if valuation.valuation_tier == "undervalued" else "unchanged"
        rec_stance = "Buy" if valuation.valuation_tier == "undervalued" else "Hold"
        rationale = (
            f"Price declined {price_chg:.1%} without fundamental deterioration; "
            "treat as market volatility rather than thesis impairment."
        )
    elif met_kpis > 0 and missed_kpis == 0 and risk_gate.status == "CLEAR":
        impact = "strengthened"
        rec_stance = "Buy" if valuation.valuation_tier == "undervalued" else "Hold"
        rationale = "Operational KPIs met or exceeded targets with CLEAR risk gate."
    else:
        impact = "unchanged"
        rec_stance = checkpoint.stance
        rationale = "No material thesis change detected since prior checkpoint."

    return ThesisHealthReport(
        ticker=checkpoint.ticker,
        checkpoint_id=checkpoint.id,
        checkpoint_version=checkpoint.version,
        original_stance=checkpoint.stance,
        impact_status=impact,
        recommended_stance=rec_stance,
        price_at_checkpoint=orig_price_f,
        current_price=cur_price,
        price_change_since_checkpoint=price_chg,
        fundamental_deterioration_detected=fundamental_deterioration,
        price_volatility_only=price_volatility_only,
        thesis_intact_but_expensive=thesis_intact_but_expensive,
        kpi_evaluations=kpi_evals,
        triggered_invalidations=triggered_invalidations,
        material_events_reviewed=material_events,
        rationale=rationale,
    )


def compute_brier_calibration(outcomes: list[CatalystOutcomeRecord]) -> CalibrationReport:
    """Compute Brier score, climatology skill score, and reliability buckets."""
    n = len(outcomes)
    if n == 0:
        return CalibrationReport(sample_count=0)

    brier = (
        sum((o.predicted_probability - (1.0 if o.outcome_occurred else 0.0)) ** 2 for o in outcomes)
        / n
    )
    base_rate = sum(1.0 for o in outcomes if o.outcome_occurred) / n
    mean_pred = sum(o.predicted_probability for o in outcomes) / n
    clim_brier = base_rate * (1.0 - base_rate)
    skill = round(1.0 - (brier / clim_brier), 4) if clim_brier > 1e-9 else None

    bucket_edges = [
        ("0-25%", 0.0, 0.25),
        ("25-50%", 0.25, 0.50),
        ("50-75%", 0.50, 0.75),
        ("75-100%", 0.75, 1.01),
    ]
    buckets: list[CalibrationBucket] = []
    for label, lo, hi in bucket_edges:
        group = [o for o in outcomes if lo <= o.predicted_probability < hi]
        if group:
            buckets.append(
                CalibrationBucket(
                    bucket_label=label,
                    count=len(group),
                    mean_predicted_prob=round(
                        sum(o.predicted_probability for o in group) / len(group), 4
                    ),
                    observed_frequency=round(
                        sum(1.0 for o in group if o.outcome_occurred) / len(group), 4
                    ),
                )
            )

    return CalibrationReport(
        sample_count=n,
        brier_score=round(brier, 4),
        skill_score_vs_climatology=skill,
        base_rate=round(base_rate, 4),
        mean_predicted_prob=round(mean_pred, 4),
        calibration_bias=round(mean_pred - base_rate, 4),
        buckets=buckets,
    )
