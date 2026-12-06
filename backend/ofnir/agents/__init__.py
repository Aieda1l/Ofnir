"""Grounded qualitative AI research agents, prompt-injection defense, and claim verifier."""

from ofnir.agents.pipeline import run_qualitative_research
from ofnir.agents.sanitize import (
    SanitizationResult,
    sanitize_untrusted_text,
    wrap_untrusted_evidence,
)
from ofnir.agents.schemas import (
    AdversarialCase,
    ClaimCategory,
    ClaimVerificationResult,
    NumericAssertion,
    NumericCheckDetail,
    QualitativeResearchReport,
    SpecialistMemo,
    StructuredClaim,
    VerificationStatus,
    VerificationSummary,
)
from ofnir.agents.verifier import (
    build_ground_truth_metric_map,
    verify_research_claims,
    verify_single_claim,
)

__all__ = [
    "AdversarialCase",
    "ClaimCategory",
    "ClaimVerificationResult",
    "NumericAssertion",
    "NumericCheckDetail",
    "QualitativeResearchReport",
    "SanitizationResult",
    "SpecialistMemo",
    "StructuredClaim",
    "VerificationStatus",
    "VerificationSummary",
    "build_ground_truth_metric_map",
    "run_qualitative_research",
    "sanitize_untrusted_text",
    "verify_research_claims",
    "verify_single_claim",
    "wrap_untrusted_evidence",
]
