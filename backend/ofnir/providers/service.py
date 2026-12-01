"""Cache-first ingestion orchestrator coordinating all $0 provider adapters."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from typing import Any

from ofnir.config import Settings
from ofnir.providers.finnhub import FinnhubNewsProvider
from ofnir.providers.fixtures import (
    FixtureFilingsProvider,
    FixtureFundamentalsProvider,
    FixtureMacroProvider,
    FixtureNewsProvider,
    FixturePriceProvider,
)
from ofnir.providers.fred import DEFAULT_MACRO_SERIES, FredMacroProvider
from ofnir.providers.protocols import (
    FilingsProvider,
    FundamentalsProvider,
    IngestionBundle,
    MacroProvider,
    NewsItem,
    NewsProvider,
    PriceProvider,
    ProviderFreshness,
    QuoteSnapshot,
)
from ofnir.providers.sec_edgar import SecEdgarProvider
from ofnir.providers.tiingo import TiingoPriceProvider
from ofnir.storage.models import CacheRecord, FilingChunk, MacroObservation
from ofnir.storage.repository import StorageRepository

MACRO_CACHE_TICKER = "__MACRO__"

DEFAULT_TTLS: dict[str, int] = {
    "filings": 86400 * 7,
    "fundamentals": 86400,
    "prices": 43200,
    "news": 3600,
    "quote": 900,
    "macro": 86400,
}


def _normalize_now(now_utc: datetime | None) -> datetime:
    if now_utc is None:
        return datetime.now(UTC)
    if now_utc.tzinfo is None:
        return now_utc.replace(tzinfo=UTC)
    return now_utc.astimezone(UTC)


def _content_hash(payload: dict[str, Any] | list[Any]) -> str:
    serialized = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _freshness_from_record(record: CacheRecord, cache_hit: bool) -> ProviderFreshness:
    return ProviderFreshness(
        provider=record.provider,
        record_type=record.record_type,
        cache_record_id=record.id,
        as_of_date=record.as_of_date,
        filed_at=record.filed_at,
        retrieved_at=record.retrieved_at,
        ttl_seconds=record.ttl_seconds,
        cache_hit=cache_hit,
    )


class DataIngestionService:
    """Coordinates cache-first ingestion across all five $0 provider boundaries."""

    def __init__(
        self,
        repo: StorageRepository,
        settings: Settings,
        filings_provider: FilingsProvider | None = None,
        fundamentals_provider: FundamentalsProvider | None = None,
        price_provider: PriceProvider | None = None,
        news_provider: NewsProvider | None = None,
        macro_provider: MacroProvider | None = None,
    ) -> None:
        self.repo = repo
        self.settings = settings
        self._is_fixture_mode = settings.ofnir_offline_fixture_mode

        if self._is_fixture_mode:
            self.filings_provider: FilingsProvider = filings_provider or FixtureFilingsProvider()
            self.fundamentals_provider: FundamentalsProvider = (
                fundamentals_provider or FixtureFundamentalsProvider()
            )
            self.price_provider: PriceProvider = price_provider or FixturePriceProvider()
            self.news_provider: NewsProvider = news_provider or FixtureNewsProvider()
            self.macro_provider: MacroProvider = macro_provider or FixtureMacroProvider()
        else:
            if filings_provider is not None and fundamentals_provider is not None:
                self.filings_provider = filings_provider
                self.fundamentals_provider = fundamentals_provider
            else:
                sec_shared = SecEdgarProvider(user_agent=settings.ofnir_sec_user_agent)
                self.filings_provider = filings_provider or sec_shared
                self.fundamentals_provider = fundamentals_provider or sec_shared
            self.price_provider = price_provider or TiingoPriceProvider(
                api_key=settings.tiingo_api_key
            )
            self.news_provider = news_provider or FinnhubNewsProvider(
                api_key=settings.finnhub_api_key
            )
            self.macro_provider = macro_provider or FredMacroProvider(api_key=settings.fred_api_key)

    def _persist_cache_record(
        self,
        *,
        ticker: str,
        provider: str,
        record_type: str,
        endpoint_or_accession: str,
        as_of_date: str,
        filed_at: str | None,
        retrieved_at: datetime,
        raw_json: dict[str, Any] | list[Any],
        summary_text: str,
    ) -> CacheRecord:
        record = CacheRecord(
            ticker=ticker,
            provider=provider,
            record_type=record_type,
            endpoint_or_accession=endpoint_or_accession,
            as_of_date=as_of_date,
            filed_at=filed_at,
            retrieved_at=retrieved_at,
            ttl_seconds=DEFAULT_TTLS[record_type],
            content_hash=_content_hash(raw_json),
            raw_json=raw_json,
            summary_text=summary_text,
        )
        self.repo.append_cache_record(record)
        return record

    def _ingest_filings(
        self,
        ticker: str,
        now_utc: datetime,
        force_refresh: bool,
    ) -> tuple[list[FilingChunk], str, str, ProviderFreshness]:
        cached = (
            None
            if force_refresh
            else self.repo.get_latest_fresh_cache(
                ticker, self.filings_provider.provider_name, "filings", now_utc=now_utc
            )
        )
        if cached is not None:
            meta = cached.raw_json if isinstance(cached.raw_json, dict) else {}
            company_name = str(meta.get("company_name", ticker))
            cik = str(meta.get("cik", ""))
            chunks = self.repo.get_chunks_by_cache_record(cached.id)
            return chunks, company_name, cik, _freshness_from_record(cached, cache_hit=True)

        fetched = self.filings_provider.fetch_filings(ticker)
        envelope: dict[str, Any] = {
            "company_name": fetched.company_name or ticker,
            "cik": fetched.cik,
            "raw": fetched.raw_json,
        }
        record = self._persist_cache_record(
            ticker=ticker,
            provider=self.filings_provider.provider_name,
            record_type="filings",
            endpoint_or_accession=fetched.endpoint_or_accession,
            as_of_date=fetched.as_of_date,
            filed_at=fetched.filed_at,
            retrieved_at=now_utc,
            raw_json=envelope,
            summary_text=fetched.summary_text,
        )
        stamped_chunks = [
            chunk.model_copy(update={"cache_record_id": record.id}) for chunk in fetched.chunks
        ]
        self.repo.insert_filing_chunks(stamped_chunks)
        stored_chunks = self.repo.get_chunks_by_cache_record(record.id)
        return (
            stored_chunks,
            fetched.company_name or ticker,
            fetched.cik,
            _freshness_from_record(record, cache_hit=False),
        )

    def _ingest_fundamentals(
        self,
        ticker: str,
        now_utc: datetime,
        force_refresh: bool,
    ) -> ProviderFreshness:
        cached = (
            None
            if force_refresh
            else self.repo.get_latest_fresh_cache(
                ticker, self.fundamentals_provider.provider_name, "fundamentals", now_utc=now_utc
            )
        )
        if cached is not None:
            return _freshness_from_record(cached, cache_hit=True)

        fetched = self.fundamentals_provider.fetch_fundamentals(ticker)
        record = self._persist_cache_record(
            ticker=ticker,
            provider=self.fundamentals_provider.provider_name,
            record_type="fundamentals",
            endpoint_or_accession=fetched.endpoint_or_accession,
            as_of_date=fetched.as_of_date,
            filed_at=fetched.filed_at,
            retrieved_at=now_utc,
            raw_json=fetched.raw_json,
            summary_text=fetched.summary_text,
        )
        stamped_facts = [
            fact.model_copy(update={"cache_record_id": record.id}) for fact in fetched.facts
        ]
        self.repo.upsert_financial_facts(stamped_facts)
        return _freshness_from_record(record, cache_hit=False)

    def _ingest_prices(
        self,
        ticker: str,
        now_utc: datetime,
        force_refresh: bool,
    ) -> ProviderFreshness:
        cached = (
            None
            if force_refresh
            else self.repo.get_latest_fresh_cache(
                ticker, self.price_provider.provider_name, "prices", now_utc=now_utc
            )
        )
        if cached is not None:
            return _freshness_from_record(cached, cache_hit=True)

        existing_bars = self.repo.get_price_bars(ticker)
        start_date: str | None = None
        if existing_bars:
            last_date = date.fromisoformat(existing_bars[-1].trade_date)
            start_date = (last_date + timedelta(days=1)).isoformat()

        fetched = self.price_provider.fetch_prices(ticker, start_date=start_date)
        effective_as_of = (
            fetched.as_of_date
            if fetched.bars or not existing_bars
            else existing_bars[-1].trade_date
        )
        record = self._persist_cache_record(
            ticker=ticker,
            provider=self.price_provider.provider_name,
            record_type="prices",
            endpoint_or_accession=fetched.endpoint_or_accession,
            as_of_date=effective_as_of,
            filed_at=None,
            retrieved_at=now_utc,
            raw_json=fetched.raw_json,
            summary_text=fetched.summary_text,
        )
        stamped_bars = [
            bar.model_copy(update={"cache_record_id": record.id}) for bar in fetched.bars
        ]
        self.repo.upsert_price_bars(stamped_bars)
        return _freshness_from_record(record, cache_hit=False)

    def _ingest_news(
        self,
        ticker: str,
        now_utc: datetime,
        force_refresh: bool,
    ) -> tuple[list[NewsItem], ProviderFreshness]:
        cached = (
            None
            if force_refresh
            else self.repo.get_latest_fresh_cache(
                ticker, self.news_provider.provider_name, "news", now_utc=now_utc
            )
        )
        if cached is not None:
            envelope = cached.raw_json if isinstance(cached.raw_json, dict) else {}
            raw_items = envelope.get("items", [])
            items = [
                NewsItem.model_validate(item).model_copy(update={"cache_record_id": cached.id})
                for item in raw_items
                if isinstance(item, dict)
            ]
            return items, _freshness_from_record(cached, cache_hit=True)

        fetched = self.news_provider.fetch_news(ticker)
        envelope: dict[str, Any] = {
            "raw": fetched.raw_json,
            "items": [item.model_dump() for item in fetched.items],
        }
        record = self._persist_cache_record(
            ticker=ticker,
            provider=self.news_provider.provider_name,
            record_type="news",
            endpoint_or_accession=fetched.endpoint_or_accession,
            as_of_date=fetched.as_of_date,
            filed_at=None,
            retrieved_at=now_utc,
            raw_json=envelope,
            summary_text=fetched.summary_text,
        )
        stamped_items = [
            item.model_copy(update={"cache_record_id": record.id}) for item in fetched.items
        ]
        return stamped_items, _freshness_from_record(record, cache_hit=False)

    def _ingest_quote(
        self,
        ticker: str,
        now_utc: datetime,
        force_refresh: bool,
    ) -> tuple[QuoteSnapshot | None, ProviderFreshness]:
        cached = (
            None
            if force_refresh
            else self.repo.get_latest_fresh_cache(
                ticker, self.news_provider.provider_name, "quote", now_utc=now_utc
            )
        )
        if cached is not None:
            envelope = cached.raw_json if isinstance(cached.raw_json, dict) else {}
            raw_quote = envelope.get("quote")
            quote = (
                QuoteSnapshot.model_validate(raw_quote).model_copy(
                    update={"cache_record_id": cached.id}
                )
                if isinstance(raw_quote, dict)
                else None
            )
            return quote, _freshness_from_record(cached, cache_hit=True)

        fetched = self.news_provider.fetch_quote(ticker)
        envelope: dict[str, Any] = {
            "raw": fetched.raw_json,
            "quote": fetched.quote.model_dump(),
        }
        record = self._persist_cache_record(
            ticker=ticker,
            provider=self.news_provider.provider_name,
            record_type="quote",
            endpoint_or_accession=fetched.endpoint_or_accession,
            as_of_date=fetched.as_of_date,
            filed_at=None,
            retrieved_at=now_utc,
            raw_json=envelope,
            summary_text=fetched.summary_text,
        )
        stamped_quote = fetched.quote.model_copy(update={"cache_record_id": record.id})
        return stamped_quote, _freshness_from_record(record, cache_hit=False)

    def _ingest_macro(
        self,
        now_utc: datetime,
        force_refresh: bool,
    ) -> tuple[list[MacroObservation], ProviderFreshness]:
        cached = (
            None
            if force_refresh
            else self.repo.get_latest_fresh_cache(
                MACRO_CACHE_TICKER,
                self.macro_provider.provider_name,
                "macro",
                now_utc=now_utc,
            )
        )
        if cached is not None:
            envelope = cached.raw_json if isinstance(cached.raw_json, dict) else {}
            series_ids = envelope.get("series_ids", DEFAULT_MACRO_SERIES)
            observations: list[MacroObservation] = []
            for series_id in series_ids:
                if isinstance(series_id, str):
                    observations.extend(self.repo.get_macro_observations(series_id))
            return observations, _freshness_from_record(cached, cache_hit=True)

        fetched = self.macro_provider.fetch_macro(DEFAULT_MACRO_SERIES)
        observed_series = sorted({obs.series_id for obs in fetched.observations})
        envelope: dict[str, Any] = {
            "raw": fetched.raw_json,
            "series_ids": observed_series or DEFAULT_MACRO_SERIES,
        }
        record = self._persist_cache_record(
            ticker=MACRO_CACHE_TICKER,
            provider=self.macro_provider.provider_name,
            record_type="macro",
            endpoint_or_accession=fetched.endpoint_or_accession,
            as_of_date=fetched.as_of_date,
            filed_at=None,
            retrieved_at=now_utc,
            raw_json=envelope,
            summary_text=fetched.summary_text,
        )
        stamped_obs = [
            obs.model_copy(update={"cache_record_id": record.id}) for obs in fetched.observations
        ]
        self.repo.upsert_macro_observations(stamped_obs)
        stored_obs: list[MacroObservation] = []
        for series_id in observed_series:
            stored_obs.extend(self.repo.get_macro_observations(series_id))
        return stored_obs, _freshness_from_record(record, cache_hit=False)

    def ingest_ticker(
        self,
        ticker: str,
        force_refresh: bool = False,
        now_utc: datetime | None = None,
    ) -> IngestionBundle:
        """Ingest or serve cached snapshots for one ticker across all providers."""
        normalized = ticker.strip().upper()
        if not normalized:
            raise ValueError("ticker must not be empty")
        reference_now = _normalize_now(now_utc)

        chunks, company_name, cik, filings_fresh = self._ingest_filings(
            normalized, reference_now, force_refresh
        )
        fundamentals_fresh = self._ingest_fundamentals(normalized, reference_now, force_refresh)
        prices_fresh = self._ingest_prices(normalized, reference_now, force_refresh)
        news_items, news_fresh = self._ingest_news(normalized, reference_now, force_refresh)
        quote, quote_fresh = self._ingest_quote(normalized, reference_now, force_refresh)
        macro_obs, macro_fresh = self._ingest_macro(reference_now, force_refresh)

        return IngestionBundle(
            ticker=normalized,
            company_name=company_name,
            cik=cik,
            is_placeholder_fixture=self._is_fixture_mode,
            financial_facts=self.repo.get_financial_facts(normalized),
            price_bars=self.repo.get_price_bars(normalized),
            filing_chunks=chunks,
            news_items=news_items,
            quote=quote,
            macro_observations=macro_obs,
            freshness=[
                filings_fresh,
                fundamentals_fresh,
                prices_fresh,
                news_fresh,
                quote_fresh,
                macro_fresh,
            ],
        )
