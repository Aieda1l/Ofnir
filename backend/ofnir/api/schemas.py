"""Pydantic v2 request and response contracts for the Ofnir FastAPI workstation API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from ofnir.agents.schemas import QualitativeResearchReport
from ofnir.discovery.screener import DiscoveryRunResult
from ofnir.portfolio.engine import PortfolioConstraints, PortfolioIntelligenceReport
from ofnir.providers.protocols import NewsItem, ProviderFreshness, QuoteSnapshot
from ofnir.quant.fundamentals import QuantMetricsReport
from ofnir.quant.valuation import ValuationAssumptions, ValuationReport
from ofnir.risk.gate import RiskGateResult
from ofnir.storage.models import (
    BusinessModelType,
    CatalystOutcomeRecord,
    FilingChunk,
    FilingMetadata,
    MacroObservation,
    PortfolioHolding,
    PriceBar,
    SecurityMasterRecord,
    ThesisCheckpoint,
    ThesisStance,
    ValidationExperimentRecord,
)
from ofnir.thesis.monitor import CalibrationReport, ThesisHealthReport
from ofnir.validation.lab import StrategyId, ValidationConfig, ValidationLabReport


class HealthResponse(BaseModel):
    """Backend liveness, SQLite WAL status, and configured provider flags."""

    status: str = "ok"
    db_path: str
    wal_mode: bool
    schema_version: int
    offline_fixture_mode: bool
    providers_configured: dict[str, bool]
    primary_llm: str = ""
    secondary_llm: str = ""
    watchlist_count: int
    available_fixture_tickers: list[str] = Field(default_factory=list)


class WatchlistItem(BaseModel):
    """Compact summary row for the left-rail watchlist and command palette."""

    ticker: str
    company_name: str
    sector: str = "Unclassified"
    business_model: BusinessModelType = "operating"
    latest_price: float | None = None
    fair_value_base: float | None = None
    margin_of_safety_base: float | None = None
    as_of_date: str | None = None
    risk_gate_status: str = "INSUFFICIENT_DATA"
    business_quality_tier: str = "insufficient_data"
    valuation_tier: str = "insufficient_data"
    last_analyzed_at: datetime | None = None
    has_dossier: bool = False
    is_placeholder_fixture: bool = False


class AnalyzeRequest(BaseModel):
    """Options for running a ticker analysis pipeline."""

    force_refresh: bool = False
    as_of_date: str | None = None


class DossierPayload(BaseModel):
    """Full investment dossier returned by GET /api/tickers/{symbol}/dossier."""

    run_id: str
    ticker: str
    company_name: str
    cik: str = ""
    created_at: datetime
    as_of_date: str | None = None
    is_placeholder_fixture: bool = False
    security_master: SecurityMasterRecord | None = None
    quant: QuantMetricsReport
    valuation: ValuationReport
    risk_gate: RiskGateResult
    qualitative: QualitativeResearchReport
    freshness: list[ProviderFreshness] = Field(default_factory=list)
    recent_prices: list[PriceBar] = Field(default_factory=list)
    recent_filings: list[FilingMetadata] = Field(default_factory=list)
    news_items: list[NewsItem] = Field(default_factory=list)
    quote: QuoteSnapshot | None = None
    macro_observations: list[MacroObservation] = Field(default_factory=list)
    reconciliation_warnings: list[str] = Field(default_factory=list)
    provider_errors: dict[str, str] = Field(default_factory=dict)
    primary_cache_ids: dict[str, str] = Field(default_factory=dict)


class RecalculateResponse(BaseModel):
    """Instant deterministic valuation recalculation result."""

    ticker: str
    assumptions: ValuationAssumptions
    valuation: ValuationReport
    elapsed_ms: float


class EvidenceChunkSnippet(BaseModel):
    """One cached filing chunk with optional highlighted FTS5 snippet."""

    form_type: str
    section_title: str
    filed_at: str
    chunk_index: int
    content: str
    highlighted_snippet: str | None = None


class EvidenceResponse(BaseModel):
    """Full provenance inspection payload for the Evidence Drawer."""

    cache_record_id: str
    ticker: str
    provider: str
    record_type: str
    endpoint_or_accession: str
    as_of_date: str
    filed_at: str | None = None
    retrieved_at: datetime
    ttl_seconds: int
    status: str
    summary_text: str
    chunks: list[EvidenceChunkSnippet] = Field(default_factory=list)
    raw_preview: dict[str, Any] | list[Any] | None = None


class ThesisCreateRequest(BaseModel):
    """User-submitted falsifiable thesis checkpoint request."""

    stance: ThesisStance
    conviction_notes: str = ""
    kpis: list[dict[str, Any]] = Field(default_factory=list)
    invalidation_triggers: list[str] = Field(min_length=1)
    catalysts: list[dict[str, Any]] = Field(default_factory=list)
    horizon: str = "long_term"
    supporting_evidence: list[str] = Field(default_factory=list)
    contradictory_evidence: list[str] = Field(default_factory=list)
    run_id: str | None = None
    parent_checkpoint_id: str | None = None


class ThesisListResponse(BaseModel):
    """Immutable versioned thesis history plus current health check."""

    ticker: str
    checkpoints: list[ThesisCheckpoint] = Field(default_factory=list)
    latest_health: ThesisHealthReport | None = None


class DiscoveryRequest(BaseModel):
    """Parameters for broad-universe deterministic opportunity discovery."""

    tickers: list[str] = Field(default_factory=list)
    as_of_date: str | None = None
    force_refresh: bool = False


class PortfolioHoldingUpsertRequest(BaseModel):
    """Create or update a portfolio position."""

    ticker: str
    shares: float = Field(gt=0.0)
    avg_cost: float = Field(gt=0.0)
    sector: str = "Unclassified"
    business_model: BusinessModelType = "operating"
    acquired_at: str | None = None
    notes: str = ""


class PortfolioEvaluateRequest(BaseModel):
    """Parameters for portfolio intelligence analysis."""

    cash_usd: float = Field(default=25_000.0, ge=0.0)
    candidate_tickers: list[str] = Field(default_factory=list)
    constraints: PortfolioConstraints = Field(default_factory=PortfolioConstraints)
    as_of_date: str | None = None


class PortfolioResponse(BaseModel):
    """Persisted holdings plus computed portfolio intelligence report."""

    holdings: list[PortfolioHolding] = Field(default_factory=list)
    report: PortfolioIntelligenceReport


class ValidationRunRequest(BaseModel):
    """Parameters for running the walk-forward Validation Laboratory."""

    tickers: list[str] = Field(default_factory=list)
    strategies: list[StrategyId] | None = None
    config: ValidationConfig = Field(default_factory=ValidationConfig)
    persist_to_ledger: bool = True


class ValidationRunResponse(BaseModel):
    """Validation Lab output plus persisted experiment IDs."""

    report: ValidationLabReport
    persisted_experiment_ids: list[str] = Field(default_factory=list)


class CatalystOutcomeCreateRequest(BaseModel):
    """Record a resolved catalyst outcome for Brier-score calibration."""

    thesis_checkpoint_id: str
    ticker: str
    catalyst_label: str
    predicted_probability: float = Field(ge=0.0, le=1.0)
    outcome_occurred: bool
    resolved_at: str
    notes: str = ""


class CalibrationOverviewResponse(BaseModel):
    """Brier-score calibration summary plus resolved outcomes and experiment ledger."""

    calibration: CalibrationReport
    outcomes: list[CatalystOutcomeRecord] = Field(default_factory=list)
    experiments: list[ValidationExperimentRecord] = Field(default_factory=list)


__all__ = [
    "AnalyzeRequest",
    "CalibrationOverviewResponse",
    "CatalystOutcomeCreateRequest",
    "DiscoveryRequest",
    "DiscoveryRunResult",
    "DossierPayload",
    "EvidenceChunkSnippet",
    "EvidenceResponse",
    "FilingChunk",
    "HealthResponse",
    "PortfolioEvaluateRequest",
    "PortfolioHoldingUpsertRequest",
    "PortfolioResponse",
    "RecalculateResponse",
    "ThesisCreateRequest",
    "ThesisListResponse",
    "ValidationRunRequest",
    "ValidationRunResponse",
    "WatchlistItem",
]
