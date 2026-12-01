"""Thread-safe client-side token-bucket rate limiter for external $0 providers."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable


class TokenBucketRateLimiter:
    """Simple token bucket enforcing outbound request rate limits."""

    def __init__(
        self,
        rate_per_sec: float,
        capacity: float,
        clock: Callable[[], float] | None = None,
    ) -> None:
        if rate_per_sec <= 0:
            raise ValueError("rate_per_sec must be positive")
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self.rate_per_sec = float(rate_per_sec)
        self.capacity = float(capacity)
        self._clock = clock or time.monotonic
        self._tokens = float(capacity)
        self._last_refill = self._clock()
        self._lock = threading.Lock()

    def _refill_locked(self, now: float) -> None:
        elapsed = max(0.0, now - self._last_refill)
        if elapsed > 0:
            self._tokens = min(self.capacity, self._tokens + elapsed * self.rate_per_sec)
            self._last_refill = now

    def try_acquire(self, tokens: float = 1.0) -> bool:
        """Attempt to consume tokens without blocking."""
        if tokens <= 0 or tokens > self.capacity:
            raise ValueError("tokens must be in (0, capacity]")
        with self._lock:
            self._refill_locked(self._clock())
            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False

    def acquire(self, tokens: float = 1.0) -> None:
        """Block until the requested number of tokens is available."""
        if tokens <= 0 or tokens > self.capacity:
            raise ValueError("tokens must be in (0, capacity]")
        while True:
            with self._lock:
                self._refill_locked(self._clock())
                if self._tokens >= tokens:
                    self._tokens -= tokens
                    return
                deficit = tokens - self._tokens
                wait_seconds = deficit / self.rate_per_sec
            time.sleep(min(wait_seconds, 0.25))
