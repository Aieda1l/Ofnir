"""Pure Pydantic domain models shared across storage, providers, quant, risk, and API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


def _normalize_ticker(value: str) -> str:
    cleaned = value.strip().upper()
    if not cleaned:
        raise ValueError("ticker must not be empty")
    return cleaned


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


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

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)

    @field_validator("retrieved_at")
    @classmethod
    def _validate_retrieved_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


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

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


class PriceBar(BaseModel):
    """Daily EOD OHLCV price record."""

    ticker: str
    trade_date: str
    open: float
    high: float
    low: float
    close: float
    adj_close: float
    volume: int
    cache_record_id: str

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


class MacroObservation(BaseModel):
    """Point-in-time FRED/ALFRED macroeconomic observation."""

    series_id: str
    obs_date: str
    realtime_start: str
    value: float
    cache_record_id: str

    @field_validator("series_id")
    @classmethod
    def _validate_series_id(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned:
            raise ValueError("series_id must not be empty")
        return cleaned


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


ThesisStance = Literal["Buy", "Watch", "Pass / Cash", "Avoid"]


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

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


class ThesisCheckpoint(ThesisCheckpointCreate):
    """Immutable persisted thesis checkpoint."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("created_at")
    @classmethod
    def _validate_created_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)
