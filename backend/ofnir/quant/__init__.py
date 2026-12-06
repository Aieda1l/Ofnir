"""Pure-Python deterministic quant, forensic, and sector-aware valuation engines."""

from ofnir.quant.fundamentals import (
    ForensicScores,
    InsiderActivitySummary,
    PriceMomentumMetrics,
    QuantMetricsReport,
    YearlyFinancialSnapshot,
    compute_price_momentum,
    compute_quant_metrics,
    summarize_insider_activity,
)
from ofnir.quant.valuation import (
    HorizonScenario,
    MonteCarloDistribution,
    ReverseDcfResult,
    SensitivityCell,
    ValuationAssumptions,
    ValuationReport,
    compute_valuation,
    solve_reverse_dcf_growth,
)

__all__ = [
    "ForensicScores",
    "HorizonScenario",
    "InsiderActivitySummary",
    "MonteCarloDistribution",
    "PriceMomentumMetrics",
    "QuantMetricsReport",
    "ReverseDcfResult",
    "SensitivityCell",
    "ValuationAssumptions",
    "ValuationReport",
    "YearlyFinancialSnapshot",
    "compute_price_momentum",
    "compute_quant_metrics",
    "compute_valuation",
    "solve_reverse_dcf_growth",
    "summarize_insider_activity",
]
