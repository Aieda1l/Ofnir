"""Pure-Python broad-universe equity screening, peer comparison, and opportunity ranking."""

from __future__ import annotations

import math
from statistics import median

from pydantic import BaseModel, Field

from ofnir.discovery.signals import (
    PILLAR_FACTOR_SPECS,
    PROVISIONAL_LONG_TERM_WEIGHTS,
    PROVISIONAL_MEDIUM_TERM_WEIGHTS,
    SIGNAL_MODEL_VERSION,
    ArchetypeDetection,
    EligibilityConfig,
    EligibilityResult,
    ResearchPriorityTier,
    SignalPillarScores,
    blended_cross_sectional_rank,
    classify_research_priority,
    compute_composite_score,
    detect_archetypes,
    evaluate_eligibility,
    extract_raw_factor_map,
)
from ofnir.quant.fundamentals import QuantMetricsReport
from ofnir.quant.valuation import ValuationReport
from ofnir.risk.gate import RiskGateResult, RiskGateStatus
from ofnir.storage.models import BusinessModelType, SecurityMasterRecord


class UniverseCandidateInput(BaseModel):
    """Deterministic inputs for one security in a broad-universe discovery screen."""

    ticker: str
    quant: QuantMetricsReport
    valuation: ValuationReport
    risk_gate: RiskGateResult
    security_master: SecurityMasterRecord | None = None


class PeerComparisonSummary(BaseModel):
    """Sector-relative peer comparison against other securities in the screened universe."""

    sector: str
    sector_peer_count: int
    peer_tickers: list[str] = Field(default_factory=list)
    sector_median_roic: float | None = None
    sector_median_ev_to_ebit: float | None = None
    sector_median_fcf_yield: float | None = None
    sector_median_momentum_12_1m: float | None = None
    roic_vs_sector_median: float | None = None
    fcf_yield_vs_sector_median: float | None = None


class RankedOpportunity(BaseModel):
    """Full deterministic discovery profile and ranking for one security."""

    ticker: str
    company_name: str
    sector: str
    business_model: BusinessModelType
    current_price: float | None = None
    fair_value_base: float | None = None
    margin_of_safety_base: float | None = None
    business_quality_tier: str
    valuation_tier: str
    risk_gate_status: RiskGateStatus
    eligibility: EligibilityResult
    pillars: SignalPillarScores
    medium_term_score: float | None = None
    long_term_score: float | None = None
    medium_term_rank: int | None = None
    long_term_rank: int | None = None
    research_priority_score: float
    research_priority_tier: ResearchPriorityTier
    archetypes: ArchetypeDetection
    peer_comparison: PeerComparisonSummary
    data_completeness: float
    is_provisional_weights: bool = True


class DiscoveryRunResult(BaseModel):
    """Structured output of a broad-universe deterministic opportunity screen."""

    as_of_date: str | None = None
    model_version: str = SIGNAL_MODEL_VERSION
    is_provisional: bool = True
    provisional_disclaimer: str = (
        "Factor pillar weights are provisional heuristics subject to "
        "walk-forward empirical validation in the Validation Laboratory."
    )
    universe_size: int
    eligible_count: int
    vetoed_count: int
    opportunities: list[RankedOpportunity] = Field(default_factory=list)
    ranked_medium_term: list[str] = Field(default_factory=list)
    ranked_long_term: list[str] = Field(default_factory=list)
    undervalued_compounders: list[str] = Field(default_factory=list)
    potential_value_traps: list[str] = Field(default_factory=list)
    quality_deteriorations: list[str] = Field(default_factory=list)
    research_queue: list[str] = Field(default_factory=list)


def _safe_median(values: list[float | None]) -> float | None:
    clean = [v for v in values if v is not None and math.isfinite(v)]
    if not clean:
        return None
    return round(float(median(clean)), 4)


def run_opportunity_discovery(
    candidates: list[UniverseCandidateInput],
    eligibility_config: EligibilityConfig | None = None,
    as_of_date: str | None = None,
) -> DiscoveryRunResult:
    """Run deterministic eligibility filtering, peer comparison, and horizon-aware ranking."""
    if not candidates:
        return DiscoveryRunResult(
            as_of_date=as_of_date,
            universe_size=0,
            eligible_count=0,
            vetoed_count=0,
        )

    # Pre-extract factor values and group by sector for cross-sectional ranking
    factor_maps: dict[str, dict[str, float | None]] = {}
    sectors_by_ticker: dict[str, str] = {}
    eligibilities: dict[str, EligibilityResult] = {}

    for cand in candidates:
        ticker = cand.ticker.upper()
        sector = cand.security_master.sector if cand.security_master else "Unclassified"
        sectors_by_ticker[ticker] = sector
        factor_maps[ticker] = extract_raw_factor_map(cand.quant, cand.valuation)
        eligibilities[ticker] = evaluate_eligibility(
            cand.quant, cand.security_master, eligibility_config
        )

    # Build universe and per-sector factor distributions (excluding hard-ineligible tickers
    # when at least 2 eligible tickers exist so broken data does not distort percentiles).
    pool_tickers = [t for t, el in eligibilities.items() if el.eligible]
    if len(pool_tickers) < 2:
        pool_tickers = [c.ticker.upper() for c in candidates]

    universe_factor_values: dict[str, list[float]] = {}
    sector_factor_values: dict[tuple[str, str], list[float]] = {}
    all_factor_names = [fname for specs in PILLAR_FACTOR_SPECS.values() for fname, _ in specs]
    for fname in all_factor_names:
        u_vals: list[float] = []
        for t in pool_tickers:
            val = factor_maps[t].get(fname)
            if val is not None and math.isfinite(val):
                u_vals.append(val)
                sec = sectors_by_ticker[t]
                sector_factor_values.setdefault((sec, fname), []).append(val)
        universe_factor_values[fname] = u_vals

    # Peer summaries by sector
    candidates_by_sector: dict[str, list[UniverseCandidateInput]] = {}
    for cand in candidates:
        sec = sectors_by_ticker[cand.ticker.upper()]
        candidates_by_sector.setdefault(sec, []).append(cand)

    opportunities: list[RankedOpportunity] = []
    for cand in candidates:
        ticker = cand.ticker.upper()
        sec = sectors_by_ticker[ticker]
        fmap = factor_maps[ticker]
        eligibility = eligibilities[ticker]

        pillar_avgs: dict[str, float | None] = {}
        missing_signals: list[str] = []
        total_factors = 0
        available_factors = 0
        for pillar_name, specs in PILLAR_FACTOR_SPECS.items():
            ranked_vals: list[float] = []
            for fname, higher_is_better in specs:
                total_factors += 1
                raw_val = fmap.get(fname)
                u_vals = universe_factor_values.get(fname, [])
                s_vals = sector_factor_values.get((sec, fname), [])
                pct = blended_cross_sectional_rank(
                    raw_val,
                    u_vals,
                    s_vals,
                    higher_is_better=higher_is_better,
                )
                if pct is None:
                    missing_signals.append(fname)
                else:
                    available_factors += 1
                    ranked_vals.append(pct)
            pillar_avgs[pillar_name] = (
                round(sum(ranked_vals) / len(ranked_vals), 2) if ranked_vals else None
            )

        pillars = SignalPillarScores(
            quality_score=pillar_avgs["quality"],
            valuation_score=pillar_avgs["valuation"],
            momentum_score=pillar_avgs["momentum"],
            capital_allocation_score=pillar_avgs["capital_allocation"],
            pillar_coverage=round(available_factors / max(total_factors, 1), 4),
            missing_signals=missing_signals,
        )

        medium_score = compute_composite_score(
            pillars, PROVISIONAL_MEDIUM_TERM_WEIGHTS, cand.risk_gate.status
        )
        long_score = compute_composite_score(
            pillars, PROVISIONAL_LONG_TERM_WEIGHTS, cand.risk_gate.status
        )
        archetypes = detect_archetypes(cand.quant, cand.valuation, cand.risk_gate)
        priority_score, priority_tier = classify_research_priority(
            eligible=eligibility.eligible,
            risk_status=cand.risk_gate.status,
            medium_term_score=medium_score,
            long_term_score=long_score,
            archetypes=archetypes,
        )

        sector_peers = candidates_by_sector.get(sec, [])
        peer_tickers = sorted(p.ticker.upper() for p in sector_peers if p.ticker.upper() != ticker)
        med_roic = _safe_median([p.quant.roic for p in sector_peers])
        med_ev_ebit = _safe_median(
            [p.quant.ev_to_ebit for p in sector_peers if (p.quant.ev_to_ebit or 0) > 0]
        )
        med_fcf_y = _safe_median([p.quant.fcf_yield for p in sector_peers])
        med_mom = _safe_median([p.quant.momentum.momentum_12_1m for p in sector_peers])

        peer_summary = PeerComparisonSummary(
            sector=sec,
            sector_peer_count=len(sector_peers),
            peer_tickers=peer_tickers,
            sector_median_roic=med_roic,
            sector_median_ev_to_ebit=med_ev_ebit,
            sector_median_fcf_yield=med_fcf_y,
            sector_median_momentum_12_1m=med_mom,
            roic_vs_sector_median=(
                round(cand.quant.roic - med_roic, 4)
                if cand.quant.roic is not None and med_roic is not None
                else None
            ),
            fcf_yield_vs_sector_median=(
                round(cand.quant.fcf_yield - med_fcf_y, 4)
                if cand.quant.fcf_yield is not None and med_fcf_y is not None
                else None
            ),
        )

        company_name = cand.security_master.company_name if cand.security_master else ticker
        opportunities.append(
            RankedOpportunity(
                ticker=ticker,
                company_name=company_name,
                sector=sec,
                business_model=cand.quant.business_model,
                current_price=cand.quant.current_price,
                fair_value_base=cand.valuation.fair_value_base,
                margin_of_safety_base=cand.valuation.margin_of_safety_base,
                business_quality_tier=cand.valuation.business_quality_tier,
                valuation_tier=cand.valuation.valuation_tier,
                risk_gate_status=cand.risk_gate.status,
                eligibility=eligibility,
                pillars=pillars,
                medium_term_score=medium_score,
                long_term_score=long_score,
                research_priority_score=priority_score,
                research_priority_tier=priority_tier,
                archetypes=archetypes,
                peer_comparison=peer_summary,
                data_completeness=cand.quant.data_completeness,
                is_provisional_weights=True,
            )
        )

    # Assign deterministic medium-term and long-term ranks (tie-break by ticker)
    mt_sorted = sorted(
        opportunities,
        key=lambda o: (
            0 if (o.eligibility.eligible and o.risk_gate_status != "VETO") else 1,
            -(o.medium_term_score if o.medium_term_score is not None else -1.0),
            o.ticker,
        ),
    )
    for idx, opp in enumerate(mt_sorted, start=1):
        opp.medium_term_rank = idx

    lt_sorted = sorted(
        opportunities,
        key=lambda o: (
            0 if (o.eligibility.eligible and o.risk_gate_status != "VETO") else 1,
            -(o.long_term_score if o.long_term_score is not None else -1.0),
            o.ticker,
        ),
    )
    for idx, opp in enumerate(lt_sorted, start=1):
        opp.long_term_rank = idx

    # Sort main list by deterministic research priority score descending
    opportunities.sort(key=lambda o: (-o.research_priority_score, o.ticker))

    research_queue = [
        o.ticker
        for o in opportunities
        if o.research_priority_tier in ("priority_1_deep_dive", "priority_2_monitor")
    ]

    return DiscoveryRunResult(
        as_of_date=as_of_date,
        universe_size=len(opportunities),
        eligible_count=sum(1 for o in opportunities if o.eligibility.eligible),
        vetoed_count=sum(1 for o in opportunities if o.risk_gate_status == "VETO"),
        opportunities=opportunities,
        ranked_medium_term=[o.ticker for o in mt_sorted],
        ranked_long_term=[o.ticker for o in lt_sorted],
        undervalued_compounders=[
            o.ticker for o in opportunities if "undervalued_compounder" in o.archetypes.tags
        ],
        potential_value_traps=[
            o.ticker for o in opportunities if "potential_value_trap" in o.archetypes.tags
        ],
        quality_deteriorations=[
            o.ticker for o in opportunities if "quality_deterioration" in o.archetypes.tags
        ],
        research_queue=research_queue,
    )
