"""Tiingo Free EOD REST price provider with corporate-action tracking and OHLC validation."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from ofnir.providers.http_client import fetch_json_with_retry
from ofnir.providers.protocols import PricesFetchResult
from ofnir.providers.rate_limit import TokenBucketRateLimiter
from ofnir.storage.models import CorporateAction, PriceBar

TIINGO_BASE_URL = "https://api.tiingo.com/tiingo/daily"


def _first_positive_float(item: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    for key in keys:
        val = item.get(key)
        if val is None or isinstance(val, bool):
            continue
        try:
            parsed = float(val)
        except (TypeError, ValueError):
            continue
        if math.isfinite(parsed) and parsed > 0.0:
            return parsed
    return None


def _first_nonneg_float(item: dict[str, Any], keys: tuple[str, ...], default: float = 0.0) -> float:
    for key in keys:
        val = item.get(key)
        if val is None or isinstance(val, bool):
            continue
        try:
            parsed = float(val)
        except (TypeError, ValueError):
            continue
        if math.isfinite(parsed) and parsed >= 0.0:
            return parsed
    return default


def _first_nonneg_int(item: dict[str, Any], keys: tuple[str, ...], default: int = 0) -> int:
    for key in keys:
        val = item.get(key)
        if val is None or isinstance(val, bool):
            continue
        try:
            parsed = int(val)
        except (TypeError, ValueError):
            continue
        if parsed >= 0:
            return parsed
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
        """Fetch daily EOD OHLCV bars and corporate actions from Tiingo."""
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

        payload: Any = fetch_json_with_retry(
            url,
            headers=headers,
            params=params,
            rate_limiters=[self.rate_limiter, self.daily_rate_limiter],
            http_client=self._http_client,
        )

        if not isinstance(payload, list):
            raise ValueError(f"Unexpected non-list Tiingo response for '{normalized}'")

        bars: list[PriceBar] = []
        actions: list[CorporateAction] = []
        skipped = 0

        for item in payload:
            if not isinstance(item, dict):
                skipped += 1
                continue
            raw_date = item.get("date")
            if not isinstance(raw_date, str) or len(raw_date.strip()) < 10:
                skipped += 1
                continue
            trade_date = raw_date.strip()[:10]
            close_px = _first_positive_float(item, ("close", "adjClose"))
            if close_px is None:
                skipped += 1
                continue
            open_px = _first_positive_float(item, ("open", "adjOpen")) or close_px
            raw_high = _first_positive_float(item, ("high", "adjHigh"))
            raw_low = _first_positive_float(item, ("low", "adjLow"))
            high_px = max(raw_high or close_px, open_px, close_px)
            low_px = min(raw_low or close_px, open_px, close_px)
            if low_px > high_px:
                low_px, high_px = high_px, low_px
            adj_close_px = _first_positive_float(item, ("adjClose", "close")) or close_px
            adj_open_px = _first_positive_float(item, ("adjOpen",))
            adj_high_px = _first_positive_float(item, ("adjHigh",))
            adj_low_px = _first_positive_float(item, ("adjLow",))
            volume = _first_nonneg_int(item, ("volume", "adjVolume"), default=0)
            adj_volume_raw = item.get("adjVolume")
            adj_volume = (
                int(adj_volume_raw)
                if isinstance(adj_volume_raw, (int, float))
                and not isinstance(adj_volume_raw, bool)
                and adj_volume_raw >= 0
                else None
            )
            split_factor = _first_positive_float(item, ("splitFactor",)) or 1.0
            div_cash = _first_nonneg_float(item, ("divCash",), default=0.0)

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
                    split_factor=split_factor,
                    div_cash=div_cash,
                    adj_open=adj_open_px,
                    adj_high=adj_high_px,
                    adj_low=adj_low_px,
                    adj_volume=adj_volume,
                )
            )
            if abs(split_factor - 1.0) > 1e-6:
                action_type = "split" if split_factor > 1.0 else "reverse_split"
                actions.append(
                    CorporateAction(
                        ticker=normalized,
                        ex_date=trade_date,
                        action_type=action_type,
                        ratio_or_amount=split_factor,
                        details={"source": self.provider_name},
                    )
                )
            if div_cash > 1e-6:
                actions.append(
                    CorporateAction(
                        ticker=normalized,
                        ex_date=trade_date,
                        action_type="dividend",
                        ratio_or_amount=div_cash,
                        details={"source": self.provider_name},
                    )
                )

        bars.sort(key=lambda bar: bar.trade_date)
        as_of = bars[-1].trade_date if bars else today_utc.isoformat()
        return PricesFetchResult(
            as_of_date=as_of,
            endpoint_or_accession=endpoint,
            raw_json=payload,
            summary_text=(
                f"Tiingo EOD prices for {normalized} ({len(bars)} bars, "
                f"{len(actions)} corporate actions, {skipped} skipped)"
            ),
            bars=bars,
            corporate_actions=actions,
            skipped_invalid_bars=skipped,
        )
