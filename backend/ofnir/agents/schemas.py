"""Strict Pydantic schemas for grounded qualitative research claims and verification."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ofnir.llm.client import LLMRouteAssignment

ClaimCategory = Literal[
    "reported_fact",
    "calculated_fact",
    "interpretation",
    "forecast",
    "assumption",
    "contradiction",
]

VerificationStatus = Literal[
    "verified",
    "mismatch",
    "missing_citation",
    "unverified_metric",
    "qualitative_grounded",
]

ConfidenceLevel = Literal["high", "medium", "low"]


class NumericAssertion(BaseModel):
    """Explicit numerical figure embedded in an AI claim for deterministic verification."""

    metric_key: str
    claimed_value: float
    unit: str = "ratio"


class StructuredClaim(BaseModel):
    """Evidence-grounded claim separating facts, interpretations, forecasts, and assumptions."""

    claim_id: str
    category: ClaimCategory
    statement: str
    supporting_evidence: list[str] = Field(default_factory=list)
    contradictory_evidence: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    cache_record_id: str = ""
    filing_section: str = ""
    numeric_assertions: list[NumericAssertion] = Field(default_factory=list)
    confidence: ConfidenceLevel = "medium"


class SpecialistMemo(BaseModel):
    """Structured output from one of the 3 lean qualitative specialists."""

    role: Literal["fundamental_footnote", "forensic_auditor", "industry_moat"]
    summary: str
    key_findings: list[str] = Field(default_factory=list)
    claims: list[StructuredClaim] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


class AdversarialCase(BaseModel):
    """Independent blind Bull-Case or Bear-Case memo."""

    side: Literal["bull", "bear"]
    headline: str
    thesis_summary: str
    core_arguments: list[str] = Field(default_factory=list)
    key_risks_or_falsifiers: list[str] = Field(default_factory=list)
    claims: list[StructuredClaim] = Field(default_factory=list)


class NumericCheckDetail(BaseModel):
    """Outcome of checking one claimed figure against deterministic ground truth."""

    metric_key: str
    claimed_value: float
    expected_value: float | None = None
    within_tolerance: bool = False
    detail: str = ""


class ClaimVerificationResult(BaseModel):
    """Deterministic audit result for one structured AI claim."""

    claim_id: str
    source_role: str
    category: ClaimCategory
    citation_valid: bool
    cache_record_id: str
    status: VerificationStatus
    numeric_checks: list[NumericCheckDetail] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class VerificationSummary(BaseModel):
    """Aggregate deterministic verification report across all AI claims."""

    total_claims: int = 0
    verified_count: int = 0
    qualitative_grounded_count: int = 0
    mismatch_count: int = 0
    missing_citation_count: int = 0
    unverified_metric_count: int = 0
    all_citations_valid: bool = True
    has_numeric_mismatch: bool = False
    claim_results: list[ClaimVerificationResult] = Field(default_factory=list)


class QualitativeResearchReport(BaseModel):
    """Complete grounded AI research bundle with blind adversarial debate and audit."""

    ticker: str
    as_of_date: str | None = None
    is_offline_deterministic: bool = False
    route_assignments: list[LLMRouteAssignment] = Field(default_factory=list)
    specialists: list[SpecialistMemo] = Field(default_factory=list)
    bull_case: AdversarialCase
    bear_case: AdversarialCase
    verification: VerificationSummary
    prompt_injection_warnings: list[str] = Field(default_factory=list)
    synthesis_warnings: list[str] = Field(default_factory=list)
