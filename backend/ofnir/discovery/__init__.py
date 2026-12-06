"""Pure-Python deterministic investment signal and broad-universe opportunity discovery engine."""

from ofnir.discovery.screener import (
    DiscoveryRunResult,
    PeerComparisonSummary,
    RankedOpportunity,
    UniverseCandidateInput,
    run_opportunity_discovery,
)
from ofnir.discovery.signals import (
    PROVISIONAL_LONG_TERM_WEIGHTS,
    PROVISIONAL_MEDIUM_TERM_WEIGHTS,
    SIGNAL_MODEL_VERSION,
    ArchetypeDetection,
    ArchetypeTag,
    EligibilityConfig,
    EligibilityResult,
    ResearchPriorityTier,
    SignalPillarScores,
    detect_archetypes,
    evaluate_eligibility,
)

__all__ = [
    "ArchetypeDetection",
    "ArchetypeTag",
    "DiscoveryRunResult",
    "EligibilityConfig",
    "EligibilityResult",
    "PROVISIONAL_LONG_TERM_WEIGHTS",
    "PROVISIONAL_MEDIUM_TERM_WEIGHTS",
    "PeerComparisonSummary",
    "RankedOpportunity",
    "ResearchPriorityTier",
    "SIGNAL_MODEL_VERSION",
    "SignalPillarScores",
    "UniverseCandidateInput",
    "detect_archetypes",
    "evaluate_eligibility",
    "run_opportunity_discovery",
]
