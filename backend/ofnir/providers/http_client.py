"""Bounded retry/backoff HTTP helper for external $0 financial providers."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

from ofnir.providers.rate_limit import TokenBucketRateLimiter

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def _parse_retry_after(headers: httpx.Headers) -> float | None:
    raw = headers.get("Retry-After")
    if not raw:
        return None
    try:
        seconds = float(raw.strip())
        return max(0.0, min(seconds, 30.0))
    except ValueError:
        return None


def fetch_json_with_retry(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, Any] | None = None,
    rate_limiters: list[TokenBucketRateLimiter] | None = None,
    http_client: httpx.Client | None = None,
    timeout: float = 30.0,
    max_attempts: int = 3,
    base_backoff_sec: float = 0.5,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Any:
    """Perform a rate-limited HTTP GET returning JSON with bounded retry on 429/5xx."""
    attempts = max(1, max_attempts)
    limiters = rate_limiters or []
    last_exc: Exception | None = None

    for attempt in range(1, attempts + 1):
        for limiter in limiters:
            limiter.acquire()
        try:
            if http_client is not None:
                response = http_client.get(url, headers=headers, params=params, timeout=timeout)
            else:
                with httpx.Client(timeout=timeout) as client:
                    response = client.get(url, headers=headers, params=params)
            status_code = getattr(response, "status_code", 200)
            if status_code in RETRYABLE_STATUS_CODES and attempt < attempts:
                retry_after = _parse_retry_after(getattr(response, "headers", httpx.Headers()))
                delay = (
                    retry_after
                    if retry_after is not None
                    else min(base_backoff_sec * (2 ** (attempt - 1)), 10.0)
                )
                sleep_fn(delay)
                continue
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            last_exc = exc
            code = exc.response.status_code if exc.response is not None else 0
            if code in RETRYABLE_STATUS_CODES and attempt < attempts:
                retry_after = (
                    _parse_retry_after(exc.response.headers) if exc.response is not None else None
                )
                delay = (
                    retry_after
                    if retry_after is not None
                    else min(base_backoff_sec * (2 ** (attempt - 1)), 10.0)
                )
                sleep_fn(delay)
                continue
            raise
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_exc = exc
            if attempt < attempts:
                delay = min(base_backoff_sec * (2 ** (attempt - 1)), 10.0)
                sleep_fn(delay)
                continue
            raise

    if last_exc is not None:
        raise last_exc
    raise RuntimeError(f"Failed to fetch JSON from {url} after {attempts} attempts")
