"""FRED / ALFRED macroeconomic series provider adapter with multi-year vintage history."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from ofnir.providers.http_client import fetch_json_with_retry
from ofnir.providers.protocols import MacroFetchResult
from ofnir.providers.rate_limit import TokenBucketRateLimiter
from ofnir.storage.models import MacroObservation

FRED_OBSERVATIONS_URL = "https://api.stlouisfed.org/fred/series/observations"
DEFAULT_MACRO_SERIES = ["DGS10", "DGS2", "FEDFUNDS", "CPIAUCSL", "BAMLH0A0HYM2", "UNRATE"]


class FredMacroProvider:
    """Adapter for FRED/ALFRED macroeconomic series (<= 100 req/min)."""

    provider_name = "fred"

    def __init__(
        self,
        api_key: str,
        rate_limiter: TokenBucketRateLimiter | None = None,
        http_client: httpx.Client | None = None,
        realtime_start: str | None = None,
        realtime_end: str | None = None,
        observation_start: str | None = None,
        limit: int = 2000,
    ) -> None:
        self.api_key = api_key.strip()
        self.rate_limiter = rate_limiter or TokenBucketRateLimiter(
            rate_per_sec=100.0 / 60.0,
            capacity=100.0,
        )
        self._http_client = http_client
        self.realtime_start = realtime_start
        self.realtime_end = realtime_end
        self.observation_start = observation_start
        self.limit = max(1, limit)

    def _fetch_series(self, series_id: str) -> list[dict[str, Any]]:
        if not self.api_key:
            raise ValueError("FRED_API_KEY must be configured for live FRED macro requests")
        default_start = (datetime.now(UTC).date() - timedelta(days=365 * 5)).isoformat()
        params: dict[str, str] = {
            "series_id": series_id,
            "api_key": self.api_key,
            "file_type": "json",
            "sort_order": "desc",
            "observation_start": self.observation_start or default_start,
            "limit": str(self.limit),
        }
        if self.realtime_start:
            params["realtime_start"] = self.realtime_start
        if self.realtime_end:
            params["realtime_end"] = self.realtime_end

        payload = fetch_json_with_retry(
            FRED_OBSERVATIONS_URL,
            params=params,
            rate_limiters=[self.rate_limiter],
            http_client=self._http_client,
        )
        obs = payload.get("observations", []) if isinstance(payload, dict) else []
        return obs if isinstance(obs, list) else []

    def fetch_macro(self, series_ids: list[str] | None = None) -> MacroFetchResult:
        """Fetch point-in-time observations for default or requested FRED series."""
        requested = [s.strip().upper() for s in (series_ids or DEFAULT_MACRO_SERIES) if s.strip()]
        today = datetime.now(UTC).date().isoformat()
        observations: list[MacroObservation] = []
        raw_by_series: dict[str, list[dict[str, Any]]] = {}

        for series_id in requested:
            raw_entries = self._fetch_series(series_id)
            raw_by_series[series_id] = raw_entries
            for entry in raw_entries:
                if not isinstance(entry, dict):
                    continue
                raw_val = entry.get("value")
                obs_date = entry.get("date")
                if not isinstance(obs_date, str) or raw_val in (None, ".", ""):
                    continue
                try:
                    numeric_val = float(raw_val)
                except (TypeError, ValueError):
                    continue
                if not math.isfinite(numeric_val):
                    continue
                rt_start = str(entry.get("realtime_start") or self.realtime_start or today)
                rt_end = str(entry.get("realtime_end") or self.realtime_end or "9999-12-31")
                observations.append(
                    MacroObservation(
                        series_id=series_id,
                        obs_date=obs_date,
                        realtime_start=rt_start,
                        realtime_end=rt_end,
                        value=numeric_val,
                        cache_record_id="",
                    )
                )

        observations.sort(key=lambda obs: (obs.series_id, obs.obs_date, obs.realtime_start))
        as_of = max((obs.obs_date for obs in observations), default=today)
        return MacroFetchResult(
            as_of_date=as_of,
            endpoint_or_accession="/fred/series/observations",
            raw_json=raw_by_series,
            summary_text=(
                f"FRED macro series {', '.join(requested)} ({len(observations)} observations)"
            ),
            observations=observations,
        )
