"""Deterministic citation and numerical claim verification engine."""

from __future__ import annotations

import math

from pydantic import BaseModel

from ofnir.agents.schemas import (
    AdversarialCase,
    ClaimVerificationResult,
    NumericCheckDetail,
    SpecialistMemo,
    StructuredClaim,
    VerificationStatus,
    VerificationSummary,
)
from ofnir.quant.fundamentals import QuantMetricsReport
from ofnir.quant.valuation import ValuationReport
from ofnir.risk.gate import RiskGateResult
from ofnir.storage.models import FinancialFact


def build_ground_truth_metric_map(
    quant: QuantMetricsReport,
    valuation: ValuationReport,
    facts: list[FinancialFact] | None = None,
) -> dict[str, float]:
    """Assemble a deterministic flat lookup of verified numeric values for claim auditing."""
    truth: dict[str, float] = {}

    def _ingest_model(obj: BaseModel) -> None:
        for field_name in type(obj).model_fields:
            val = getattr(obj, field_name, None)
            if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
                truth[field_name] = float(val)

    _ingest_model(quant)
    _ingest_model(quant.forensics)
    _ingest_model(quant.momentum)
    _ingest_model(quant.insider_activity)
    _ingest_model(valuation)
    _ingest_model(valuation.reverse_dcf)

    # Add latest raw FinancialFact values as fallback keys
    if facts:
        sorted_facts = sorted(facts, key=lambda f: (f.period_end, f.filed_at))
        for f in sorted_facts:
            if math.isfinite(f.value) and f.metric not in truth:
                truth[f.metric] = float(f.value)

    return truth


def _within_tolerance(
    claimed: float,
    expected: float,
    *,  # keyword-only
    rel_tol: float = 0.025,
    abs_tol: float = 0.005,
) -> bool:
    if not (math.isfinite(claimed) and math.isfinite(expected)):
        return False
    diff = abs(claimed - expected)
    if diff <= abs_tol:
        return True
    scale = max(abs(expected), 1e-9)
    return (diff / scale) <= rel_tol


def verify_single_claim(
    claim: StructuredClaim,
    *,  # keyword-only
    source_role: str,
    valid_cache_ids: set[str],
    ground_truth: dict[str, float],
    risk_gate: RiskGateResult,
    rel_tol: float = 0.025,
    abs_tol: float = 0.005,
) -> ClaimVerificationResult:
    """Deterministically audit citation provenance, numerical tolerances, and risk consistency."""
    issues: list[str] = []
    cid = claim.cache_record_id.strip()
    citation_valid = bool(cid) and cid in valid_cache_ids
    if not citation_valid:
        issues.append(f"Claim '{claim.claim_id}' lacks a valid cache_record_id (got {cid!r}).")

    numeric_checks: list[NumericCheckDetail] = []
    has_mismatch = False
    has_unverified_metric = False
    for assertion in claim.numeric_assertions:
        expected = ground_truth.get(assertion.metric_key)
        if expected is None:
            has_unverified_metric = True
            numeric_checks.append(
                NumericCheckDetail(
                    metric_key=assertion.metric_key,
                    claimed_value=assertion.claimed_value,
                    expected_value=None,
                    within_tolerance=False,
                    detail=f"Metric '{assertion.metric_key}' not present in deterministic truth.",
                )
            )
            issues.append(f"Unverified metric key '{assertion.metric_key}'.")
            continue
        ok = _within_tolerance(assertion.claimed_value, expected, rel_tol=rel_tol, abs_tol=abs_tol)
        if not ok:
            has_mismatch = True
            issues.append(
                f"Numeric mismatch on '{assertion.metric_key}': claimed "
                f"{assertion.claimed_value:.4f} vs deterministic {expected:.4f}."
            )
        numeric_checks.append(
            NumericCheckDetail(
                metric_key=assertion.metric_key,
                claimed_value=assertion.claimed_value,
                expected_value=round(expected, 6),
                within_tolerance=ok,
                detail=(
                    "Matched deterministic value within tolerance."
                    if ok
                    else f"Outside tolerance (expected {expected:.4f})."
                ),
            )
        )

    # Check qualitative consistency against non-overridable Hard Risk Gate VETO
    lower_stmt = claim.statement.lower()
    if risk_gate.status == "VETO" and any(
        phrase in lower_stmt
        for phrase in ("no financial distress", "risk gate is clear", "zero solvency risk")
    ):
        has_mismatch = True
        issues.append("Claim contradicts active non-overridable Hard Risk Gate VETO.")

    if has_mismatch:
        status: VerificationStatus = "mismatch"
    elif not citation_valid:
        status = "missing_citation"
    elif has_unverified_metric:
        status = "unverified_metric"
    elif numeric_checks:
        status = "verified"
    else:
        status = "qualitative_grounded"

    return ClaimVerificationResult(
        claim_id=claim.claim_id,
        source_role=source_role,
        category=claim.category,
        citation_valid=citation_valid,
        cache_record_id=cid,
        status=status,
        numeric_checks=numeric_checks,
        issues=issues,
    )


def verify_research_claims(
    specialists: list[SpecialistMemo],
    bull_case: AdversarialCase,
    bear_case: AdversarialCase,
    *,  # keyword-only
    valid_cache_ids: set[str],
    quant: QuantMetricsReport,
    valuation: ValuationReport,
    risk_gate: RiskGateResult,
    facts: list[FinancialFact] | None = None,
    rel_tol: float = 0.025,
    abs_tol: float = 0.005,
) -> VerificationSummary:
    """Audit every claim across specialist memos and adversarial Bull/Bear passes."""
    truth = build_ground_truth_metric_map(quant, valuation, facts)
    results: list[ClaimVerificationResult] = []

    for memo in specialists:
        for claim in memo.claims:
            results.append(
                verify_single_claim(
                    claim,
                    source_role=memo.role,
                    valid_cache_ids=valid_cache_ids,
                    ground_truth=truth,
                    risk_gate=risk_gate,
                    rel_tol=rel_tol,
                    abs_tol=abs_tol,
                )
            )
    for case in (bull_case, bear_case):
        for claim in case.claims:
            results.append(
                verify_single_claim(
                    claim,
                    source_role=case.side,
                    valid_cache_ids=valid_cache_ids,
                    ground_truth=truth,
                    risk_gate=risk_gate,
                    rel_tol=rel_tol,
                    abs_tol=abs_tol,
                )
            )

    verified_n = sum(1 for r in results if r.status == "verified")
    qual_n = sum(1 for r in results if r.status == "qualitative_grounded")
    mismatch_n = sum(1 for r in results if r.status == "mismatch")
    missing_cit_n = sum(1 for r in results if r.status == "missing_citation")
    unverified_n = sum(1 for r in results if r.status == "unverified_metric")

    return VerificationSummary(
        total_claims=len(results),
        verified_count=verified_n,
        qualitative_grounded_count=qual_n,
        mismatch_count=mismatch_n,
        missing_citation_count=missing_cit_n,
        unverified_metric_count=unverified_n,
        all_citations_valid=(missing_cit_n == 0),
        has_numeric_mismatch=(mismatch_n > 0),
        claim_results=results,
    )
