"""Pure Pydantic domain models for Ofnir storage (zero sqlite3/db imports)."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator, model_validator


def _normalize_ticker(value: str) -> str:
    cleaned = value.strip().upper()
    if not cleaned:
        raise ValueError("ticker must not be empty")
    return cleaned


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _require_finite(value: float, field_name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be finite")
    return value


CacheRecordStatus = Literal["complete", "partial", "failed"]


class CacheRecord(BaseModel):
    """Append-only raw data provenance entry."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    ticker: str
    provider: str
    record_type: str
    endpoint_or_accession: str = ""
    as_of_date: str
    filed_at: str | None = None
    retrieved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    ttl_seconds: int = Field(default=86400, ge=0)
    content_hash: str
    raw_json: dict[str, Any] | list[Any] = Field(default_factory=dict)
    summary_text: str = ""
    status: CacheRecordStatus = "complete"
    error_message: str | None = None

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("retrieved_at")
    @classmethod
    def _validate_retrieved_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class FilingMetadata(BaseModel):
    """Catalog entry for an SEC filing across 10-K, 10-Q, 8-K, Form 4, DEF 14A, 13D/G, 20-F/6-K."""

    accession_no: str
    ticker: str
    cik: str = ""
    form_type: str
    filed_at: str
    accepted_at: str | None = None
    report_date: str | None = None
    primary_document: str = ""
    is_amendment: bool = False
    items: list[str] = Field(default_factory=list)
    description: str = ""
    cache_record_id: str = ""

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("form_type")
    @classmethod
    def _validate_form_type(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("form_type must not be empty")
        return cleaned


class FilingChunk(BaseModel):
    """Indexed section excerpt from a cached SEC filing."""

    id: int | None = None
    cache_record_id: str
    ticker: str
    form_type: str
    section_title: str
    filed_at: str
    chunk_index: int = Field(ge=0)
    content: str
    accession_no: str = ""

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


class FinancialFact(BaseModel):
    """Point-in-time normalized financial line item preserving original filing date."""

    ticker: str
    metric: str
    fiscal_year: int
    fiscal_period: str
    period_end: str
    filed_at: str
    accession_no: str
    value: float
    unit: str = "USD"
    cache_record_id: str
    period_start: str | None = None
    duration_days: int | None = None
    form_type: str = ""
    xbrl_tag: str = ""
    is_derived: bool = False
    currency: str = "USD"

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("value")
    @classmethod
    def _validate_value(cls, value: float) -> float:
        return _require_finite(value, "value")


class PriceBar(BaseModel):
    """Daily EOD OHLCV price record with raw and split/dividend-adjusted series."""

    ticker: str
    trade_date: str
    open: float
    high: float
    low: float
    close: float
    adj_close: float
    volume: int = Field(ge=0)
    cache_record_id: str
    split_factor: float = Field(default=1.0, gt=0.0)
    div_cash: float = Field(default=0.0, ge=0.0)
    adj_open: float | None = None
    adj_high: float | None = None
    adj_low: float | None = None
    adj_volume: int | None = None

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @model_validator(mode="after")
    def _validate_ohlc(self) -> PriceBar:
        for field_name in ("open", "high", "low", "close", "adj_close", "split_factor", "div_cash"):
            _require_finite(getattr(self, field_name), field_name)
        if (
            self.open <= 0
            or self.high <= 0
            or self.low <= 0
            or self.close <= 0
            or self.adj_close <= 0
        ):
            raise ValueError("price bar prices must be strictly positive")
        if self.high < self.low:
            raise ValueError("price bar high must be >= low")
        return self


CorporateActionType = Literal[
    "split",
    "reverse_split",
    "dividend",
    "spinoff",
    "merger",
    "ticker_change",
    "delisting",
]


class CorporateAction(BaseModel):
    """Explicit corporate action event affecting price continuity or share counts."""

    ticker: str
    ex_date: str
    action_type: CorporateActionType
    ratio_or_amount: float
    details: dict[str, Any] = Field(default_factory=dict)
    cache_record_id: str = ""

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("ratio_or_amount")
    @classmethod
    def _validate_ratio_or_amount(cls, value: float) -> float:
        return _require_finite(value, "ratio_or_amount")


class InsiderTransaction(BaseModel):
    """SEC Form 4 insider purchase/sale/exercise record."""

    ticker: str
    accession_no: str
    filed_at: str
    transaction_date: str
    insider_name: str
    insider_title: str = ""
    is_officer: bool = False
    is_director: bool = False
    is_ten_percent_owner: bool = False
    transaction_code: str
    shares: float
    price_per_share: float | None = None
    shares_owned_after: float | None = None
    is_direct: bool = True
    cache_record_id: str = ""

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("shares")
    @classmethod
    def _validate_shares(cls, value: float) -> float:
        return _require_finite(value, "shares")


class MacroObservation(BaseModel):
    """Point-in-time FRED/ALFRED macroeconomic observation."""

    series_id: str
    obs_date: str
    realtime_start: str
    value: float
    cache_record_id: str
    realtime_end: str = "9999-12-31"

    @field_validator("series_id")
    @classmethod
    def _validate_series_id(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("series_id must not be empty")
        return cleaned

    @field_validator("value")
    @classmethod
    def _validate_value(cls, value: float) -> float:
        return _require_finite(value, "value")


BusinessModelType = Literal[
    "operating",
    "software",
    "bank",
    "insurance",
    "reit",
    "utility",
    "commodity",
    "biopharma",
    "conglomerate",
    "distressed",
]

SecurityStatus = Literal["active", "delisted", "acquired", "bankrupt"]


class SecurityMasterRecord(BaseModel):
    """Canonical security universe metadata for discovery and sector-aware analysis."""

    ticker: str
    cik: str = ""
    company_name: str = ""
    sector: str = "Unknown"
    industry: str = "Unknown"
    business_model: BusinessModelType = "operating"
    exchange: str = "US"
    status: SecurityStatus = "active"
    delisted_date: str | None = None
    fiscal_year_end_mmdd: str | None = None
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("updated_at")
    @classmethod
    def _validate_updated_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class DossierRunRecord(BaseModel):
    """Persisted deterministic + qualitative dossier analysis snapshot."""

    run_id: str = Field(default_factory=lambda: str(uuid4()))
    ticker: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    quant_json: dict[str, Any] = Field(default_factory=dict)
    risk_json: dict[str, Any] = Field(default_factory=dict)
    qualitative_json: dict[str, Any] = Field(default_factory=dict)
    data_freshness_json: dict[str, Any] = Field(default_factory=dict)
    is_placeholder_fixture: bool = False

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


ThesisStance = Literal["Buy", "Watch", "Pass / Cash", "Avoid", "Hold", "Reduce", "Exit"]


class ThesisCheckpointCreate(BaseModel):
    """Input payload for recording a new immutable thesis checkpoint."""

    ticker: str
    run_id: str | None = None
    stance: ThesisStance
    conviction_notes: str = ""
    kpis: list[dict[str, Any]] = Field(default_factory=list)
    invalidation_triggers: list[str] = Field(default_factory=list)
    catalysts: list[dict[str, Any]] = Field(default_factory=list)
    valuation_snapshot: dict[str, Any] = Field(default_factory=dict)
    horizon: str = "long_term"
    expected_annual_return: float | None = None
    confidence_band: str = "medium"
    supporting_evidence: list[str] = Field(default_factory=list)
    contradictory_evidence: list[str] = Field(default_factory=list)
    parent_checkpoint_id: str | None = None

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


class ThesisCheckpoint(ThesisCheckpointCreate):
    """Immutable persisted thesis checkpoint."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    version: int = 1

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class PortfolioHolding(BaseModel):
    """Persisted personal portfolio position for portfolio-aware decision support."""

    ticker: str
    shares: float = Field(ge=0.0)
    avg_cost: float = Field(gt=0.0)
    sector: str = "Unclassified"
    business_model: BusinessModelType = "operating"
    acquired_at: str | None = None
    notes: str = ""
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("shares", "avg_cost")
    @classmethod
    def _validate_finite_nums(cls, value: float) -> float:
        return _require_finite(value, "holding_numeric")

    @field_validator("updated_at")
    @classmethod
    def _validate_updated_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


TradeSide = Literal["BUY", "SELL"]


class PaperTradeRecord(BaseModel):
    """Immutable prospective paper-portfolio trade execution record."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    portfolio_name: str
    strategy_id: str
    trade_date: str
    ticker: str
    side: TradeSide
    shares: float = Field(gt=0.0)
    price: float = Field(gt=0.0)
    gross_notional: float = Field(ge=0.0)
    commission_usd: float = Field(default=0.0, ge=0.0)
    slippage_usd: float = Field(default=0.0, ge=0.0)
    rationale: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class PaperPortfolioSnapshot(BaseModel):
    """Immutable point-in-time snapshot of a prospective paper portfolio."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    portfolio_name: str
    strategy_id: str
    as_of_date: str
    cash_usd: float
    equity_value_usd: float
    total_value_usd: float
    holdings: dict[str, float] = Field(default_factory=dict)
    cumulative_return: float = 0.0
    max_drawdown: float = 0.0
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


ExperimentStatus = Literal["completed", "failed", "provisional"]


class ValidationExperimentRecord(BaseModel):
    """Immutable versioned experiment ledger entry (preserves both passing and failed runs)."""

    experiment_id: str = Field(default_factory=lambda: str(uuid4()))
    strategy_id: str
    strategy_version: str
    as_of_start: str
    as_of_end: str
    universe_tickers: list[str] = Field(default_factory=list)
    parameters: dict[str, Any] = Field(default_factory=dict)
    metrics: dict[str, Any] = Field(default_factory=dict)
    bias_disclosures: list[str] = Field(default_factory=list)
    status: ExperimentStatus = "completed"
    notes: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class CatalystOutcomeRecord(BaseModel):
    """Resolved binary catalyst prediction for Brier-score forecast calibration."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    thesis_checkpoint_id: str
    ticker: str
    catalyst_label: str
    predicted_probability: float = Field(ge=0.0, le=1.0)
    outcome_occurred: bool
    resolved_at: str
    notes: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)
