"""Tiingo Free EOD REST price provider with incremental startDate delta support."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from ofnir.providers.protocols import PricesFetchResult
from ofnir.providers.rate_limit import TokenBucketRateLimiter
from ofnir.storage.models import PriceBar

TIINGO_BASE_URL = "https://api.tiingo.com/tiingo/daily"


def _first_float(item: dict[str, Any], keys: tuple[str, ...], default: float = 0.0) -> float:
    for key in keys:
        val = item.get(key)
        if val is None or isinstance(val, bool):
            continue
        try:
            return float(val)
        except (TypeError, ValueError):
            continue
    return default


def _first_int(item: dict[str, Any], keys: tuple[str, ...], default: int = 0) -> int:
    for key in keys:
        val = item.get(key)
        if val is None or isinstance(val, bool):
            continue
        try:
            return int(val)
        except (TypeError, ValueError):
            continue
    return default


class TiingoPriceProvider:
    """Adapter for Tiingo Free EOD daily adjusted price history (<= 45 req/hr, <= 900/day)."""

    provider_name = "tiingo"

    def __init__(
        self,
        api_key: str,
        rate_limiter: TokenBucketRateLimiter | None = None,
        daily_rate_limiter: TokenBucketRateLimiter | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key.strip()
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(
            rate_per_sec=45.0 / 3600.0,
            capacity=45.0,
        )
        self.daily_rate_limiter = daily_rate_limiter or TokenBucketRateLimiter(
            rate_per_sec=900.0 / 86400.0,
            capacity=900.0,
        )
        self._http_client = http_client

    def fetch_prices(self, ticker: str, start_date: str | None = None) -> PricesFetchResult:
        """Fetch daily EOD OHLCV bars from Tiingo, using start_date for incremental deltas."""
        if not self.api_key:
            raise ValueError("TIINGO_API_KEY must be configured for live Tiingo price fetches")

        normalized = ticker.strip().upper()
        today_utc = datetime.now(UTC).date()
        effective_start = start_date or (today_utc - timedelta(days=365 * 5)).isoformat()
        endpoint = f"/tiingo/daily/{normalized}/prices"
        url = f"{TIINGO_BASE_URL}/{normalized}/prices"
        headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": "application/json",
        }
        params = {"startDate": effective_start}

        self.rate_limiter.acquire()
        self.daily_rate_limiter.acquire()
        if self._http_client is not None:
            response = self._http_client.get(url, headers=headers, params=params, timeout=30.0)
            response.raise_for_status()
            payload: Any = response.json()
        else:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url, headers=headers, params=params)
                response.raise_for_status()
                payload = response.json()

        if not isinstance(payload, list):
            raise ValueError(f"Unexpected non-list Tiingo response for '{normalized}'")

        bars: list[PriceBar] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            raw_date = item.get("date")
            if not isinstance(raw_date, str) or len(raw_date.strip()) < 10:
                continue
            trade_date = raw_date.strip()[:10]
            # Keep open/high/low/close on the same unadjusted basis to preserve OHLC invariants;
            # store split/dividend-adjusted close separately in adj_close.
            close_px = _first_float(item, ("close", "adjClose"), default=0.0)
            open_px = _first_float(item, ("open", "adjOpen"), default=close_px)
            high_px = _first_float(item, ("high", "adjHigh"), default=max(open_px, close_px))
            low_px = _first_float(item, ("low", "adjLow"), default=min(open_px, close_px))
            adj_close_px = _first_float(item, ("adjClose", "close"), default=close_px)
            volume = _first_int(item, ("volume", "adjVolume"), default=0)
            bars.append(
                PriceBar(
                    ticker=normalized,
                    trade_date=trade_date,
                    open=open_px,
                    high=high_px,
                    low=low_px,
                    close=close_px,
                    adj_close=adj_close_px,
                    volume=volume,
                    cache_record_id="",
                )
            )

        bars.sort(key=lambda bar: bar.trade_date)
        as_of = bars[-1].trade_date if bars else today_utc.isoformat()
        return PricesFetchResult(
            as_of_date=as_of,
            endpoint_or_accession=endpoint,
            raw_json=payload,
            summary_text=(
                f"Tiingo EOD prices for {normalized} ({len(bars)} bars from {effective_start})"
            ),
            bars=bars,
        )
