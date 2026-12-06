"""Strict provider adapter Protocols and canonical ingestion DTOs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field, field_validator

from ofnir.storage.models import (
    BusinessModelType,
    CorporateAction,
    FilingChunk,
    FilingMetadata,
    FinancialFact,
    InsiderTransaction,
    MacroObservation,
    PriceBar,
    SecurityMasterRecord,
)


def _normalize_ticker(value: str) -> str:
    cleaned = value.strip().upper()
    if not cleaned:
        raise ValueError("ticker must not be empty")
    return cleaned


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class NewsItem(BaseModel):
    """Normalized financial news item from a news provider."""

    provider_article_id: str
    ticker: str
    headline: str
    summary: str = ""
    source: str = ""
    url: str = ""
    published_at: str
    cache_record_id: str = ""

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


class QuoteSnapshot(BaseModel):
    """Latest spot price snapshot from a quote provider (strictly positive when present)."""

    ticker: str
    price: float = Field(gt=0.0)
    as_of_date: str
    source: str
    cache_record_id: str = ""

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


class FilingsFetchResult(BaseModel):
    """Output contract for a FilingsProvider fetch."""

    as_of_date: str
    filed_at: str | None = None
    endpoint_or_accession: str = ""
    raw_json: dict[str, Any] | list[Any] = Field(default_factory=dict)
    summary_text: str = ""
    company_name: str = ""
    cik: str = ""
    sector: str = "Unknown"
    industry: str = "Unknown"
    business_model: BusinessModelType = "operating"
    fiscal_year_end_mmdd: str | None = None
    filings: list[FilingMetadata] = Field(default_factory=list)
    chunks: list[FilingChunk] = Field(default_factory=list)
    insider_transactions: list[InsiderTransaction] = Field(default_factory=list)


class FundamentalsFetchResult(BaseModel):
    """Output contract for a FundamentalsProvider fetch."""

    as_of_date: str
    filed_at: str | None = None
    endpoint_or_accession: str = ""
    raw_json: dict[str, Any] | list[Any] = Field(default_factory=dict)
    summary_text: str = ""
    facts: list[FinancialFact] = Field(default_factory=list)
    reconciliation_warnings: list[str] = Field(default_factory=list)


class PricesFetchResult(BaseModel):
    """Output contract for a PriceProvider fetch."""

    as_of_date: str
    endpoint_or_accession: str = ""
    raw_json: dict[str, Any] | list[Any] = Field(default_factory=dict)
    summary_text: str = ""
    bars: list[PriceBar] = Field(default_factory=list)
    corporate_actions: list[CorporateAction] = Field(default_factory=list)
    skipped_invalid_bars: int = 0


class NewsFetchResult(BaseModel):
    """Output contract for a NewsProvider news fetch."""

    as_of_date: str
    endpoint_or_accession: str = ""
    raw_json: dict[str, Any] | list[Any] = Field(default_factory=dict)
    summary_text: str = ""
    items: list[NewsItem] = Field(default_factory=list)


class QuoteFetchResult(BaseModel):
    """Output contract for a NewsProvider spot quote fetch (quote=None if unavailable)."""

    as_of_date: str
    endpoint_or_accession: str = ""
    raw_json: dict[str, Any] | list[Any] = Field(default_factory=dict)
    summary_text: str = ""
    quote: QuoteSnapshot | None = None
    warning: str | None = None


class MacroFetchResult(BaseModel):
    """Output contract for a MacroProvider fetch."""

    as_of_date: str
    endpoint_or_accession: str = ""
    raw_json: dict[str, Any] | list[Any] = Field(default_factory=dict)
    summary_text: str = ""
    observations: list[MacroObservation] = Field(default_factory=list)


ProviderDeliveryStatus = Literal["ok", "stale_fallback", "degraded", "failed"]


class ProviderFreshness(BaseModel):
    """Freshness, provenance, and degradation status for one provider payload."""

    provider: str
    record_type: str
    cache_record_id: str
    as_of_date: str
    filed_at: str | None = None
    retrieved_at: datetime
    ttl_seconds: int
    cache_hit: bool
    status: ProviderDeliveryStatus = "ok"
    error_message: str | None = None

    @field_validator("retrieved_at")
    @classmethod
    def _validate_retrieved_at(cls, value: datetime) -> datetime:
        return _ensure_utc(value)


class IngestionBundle(BaseModel):
    """Complete cached dataset assembled for downstream quant and risk stages."""

    ticker: str
    company_name: str = ""
    cik: str = ""
    as_of_date: str | None = None
    is_placeholder_fixture: bool = False
    security_master: SecurityMasterRecord | None = None
    filings: list[FilingMetadata] = Field(default_factory=list)
    financial_facts: list[FinancialFact] = Field(default_factory=list)
    price_bars: list[PriceBar] = Field(default_factory=list)
    corporate_actions: list[CorporateAction] = Field(default_factory=list)
    insider_transactions: list[InsiderTransaction] = Field(default_factory=list)
    filing_chunks: list[FilingChunk] = Field(default_factory=list)
    news_items: list[NewsItem] = Field(default_factory=list)
    quote: QuoteSnapshot | None = None
    macro_observations: list[MacroObservation] = Field(default_factory=list)
    freshness: list[ProviderFreshness] = Field(default_factory=list)
    reconciliation_warnings: list[str] = Field(default_factory=list)
    provider_errors: dict[str, str] = Field(default_factory=dict)

    @field_validator("ticker")
    @classmethod
    def _validate_ticker(cls, value: str) -> str:
        return _normalize_ticker(value)


@runtime_checkable
class FilingsProvider(Protocol):
    provider_name: str

    def fetch_filings(self, ticker: str) -> FilingsFetchResult: ...


@runtime_checkable
class FundamentalsProvider(Protocol):
    provider_name: str

    def fetch_fundamentals(self, ticker: str) -> FundamentalsFetchResult: ...


@runtime_checkable
class PriceProvider(Protocol):
    provider_name: str

    def fetch_prices(self, ticker: str, start_date: str | None = None) -> PricesFetchResult: ...


@runtime_checkable
class NewsProvider(Protocol):
    provider_name: str

    def fetch_news(self, ticker: str) -> NewsFetchResult: ...

    def fetch_quote(self, ticker: str) -> QuoteFetchResult: ...


@runtime_checkable
class MacroProvider(Protocol):
    provider_name: str

    def fetch_macro(self, series_ids: list[str] | None = None) -> MacroFetchResult: ...
