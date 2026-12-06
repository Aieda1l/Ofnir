"""Finnhub Free provider adapter restricted strictly to /company-news and /quote."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from ofnir.providers.http_client import fetch_json_with_retry
from ofnir.providers.protocols import NewsFetchResult, NewsItem, QuoteFetchResult, QuoteSnapshot
from ofnir.providers.rate_limit import TokenBucketRateLimiter

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"
ALLOWED_FINNHUB_PATHS = {"/company-news", "/quote"}


def _safe_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    cleaned = str(value).strip()
    return cleaned if cleaned else default


def _positive_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(parsed) or parsed <= 0.0:
        return None
    return parsed


def _safe_timestamp_iso(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return datetime.fromtimestamp(int(value), tz=UTC).isoformat()
        except (OSError, OverflowError, ValueError):
            pass
    return datetime.now(UTC).isoformat()


class FinnhubNewsProvider:
    """Adapter for Finnhub Free news and spot quotes (never paid /stock/candle)."""

    provider_name = "finnhub"

    def __init__(
        self,
        api_key: str,
        rate_limiter: TokenBucketRateLimiter | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(
            rate_per_sec=50.0 / 60.0,
            capacity=50.0,
        )
        self._http_client = http_client

    def validate_endpoint_path(self, path: str) -> str:
        """Reject paid /stock/candle endpoints and enforce allowlisted free paths."""
        normalized_path = "/" + path.split("?", 1)[0].strip().lstrip("/")
        if "stock/candle" in normalized_path.lower():
            raise ValueError(
                "Finnhub /stock/candle endpoint is paid and strictly forbidden in Ofnir"
            )
        if normalized_path not in ALLOWED_FINNHUB_PATHS:
            raise ValueError(
                f"Finnhub endpoint '{normalized_path}' is not allowlisted; "
                f"allowed paths: {sorted(ALLOWED_FINNHUB_PATHS)}"
            )
        return normalized_path

    def _get_json(self, path: str, params: dict[str, Any]) -> Any:
        safe_path = self.validate_endpoint_path(path)
        if not self.api_key:
            raise ValueError("FINNHUB_API_KEY must be configured for live Finnhub requests")
        url = f"{FINNHUB_BASE_URL}{safe_path}"
        query = {**params, "token": self.api_key}
        return fetch_json_with_retry(
            url,
            params=query,
            rate_limiters=[self.rate_limiter],
            http_client=self._http_client,
        )

    def fetch_news(self, ticker: str) -> NewsFetchResult:
        """Fetch recent company news via Finnhub /company-news."""
        normalized = ticker.strip().upper()
        today = datetime.now(UTC).date()
        from_date = (today - timedelta(days=30)).isoformat()
        to_date = today.isoformat()
        payload = self._get_json(
            "/company-news",
            {"symbol": normalized, "from": from_date, "to": to_date},
        )
        articles = payload if isinstance(payload, list) else []
        items: list[NewsItem] = []
        for idx, entry in enumerate(articles[:20]):
            if not isinstance(entry, dict):
                continue
            items.append(
                NewsItem(
                    provider_article_id=_safe_str(entry.get("id"), default=str(idx)),
                    ticker=normalized,
                    headline=_safe_str(entry.get("headline")),
                    summary=_safe_str(entry.get("summary")),
                    source=_safe_str(entry.get("source"), default="Finnhub"),
                    url=_safe_str(entry.get("url")),
                    published_at=_safe_timestamp_iso(entry.get("datetime")),
                    cache_record_id="",
                )
            )
        return NewsFetchResult(
            as_of_date=to_date,
            endpoint_or_accession="/company-news",
            raw_json=articles[:20],
            summary_text=f"Finnhub company news for {normalized} ({len(items)} items)",
            items=items,
        )

    def fetch_quote(self, ticker: str) -> QuoteFetchResult:
        """Fetch latest spot quote via Finnhub /quote; never fabricate zero prices."""
        normalized = ticker.strip().upper()
        payload = self._get_json("/quote", {"symbol": normalized})
        data = payload if isinstance(payload, dict) else {}
        price = _positive_float(data.get("c"))
        today = datetime.now(UTC).date().isoformat()
        if price is None:
            return QuoteFetchResult(
                as_of_date=today,
                endpoint_or_accession="/quote",
                raw_json=data,
                summary_text=f"Finnhub spot quote unavailable for {normalized}",
                quote=None,
                warning=f"Missing or non-positive spot quote price for {normalized}",
            )
        quote = QuoteSnapshot(
            ticker=normalized,
            price=price,
            as_of_date=today,
            source=self.provider_name,
            cache_record_id="",
        )
        return QuoteFetchResult(
            as_of_date=today,
            endpoint_or_accession="/quote",
            raw_json=data,
            summary_text=f"Finnhub spot quote for {normalized}: {price:.2f}",
            quote=quote,
        )
