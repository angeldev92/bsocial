"""Rate limiting with a pluggable backend.

The in-process backend is the development default and is correct for a single
worker. A shared backend (Redis) implements the same `RateLimitBackend`
interface for multi-worker deployments; see docs/DECISIONS.md.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Protocol

from app.core.config import settings
from app.core.errors import RateLimitedError


class RateLimitBackend(Protocol):
    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]: ...


class InMemoryRateLimitBackend:
    """Sliding-window counters kept in process memory."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def hit(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = int(max(1, window_seconds - (now - bucket[0])))
            return False, retry_after
        bucket.append(now)
        return True, 0

    def reset(self) -> None:
        self._hits.clear()


_backend: RateLimitBackend = InMemoryRateLimitBackend()


def set_backend(backend: RateLimitBackend) -> None:
    global _backend
    _backend = backend


def get_backend() -> RateLimitBackend:
    return _backend


def enforce(key: str, *, limit: int, window_seconds: int = 60) -> None:
    if not settings.rate_limit_enabled:
        return
    allowed, retry_after = _backend.hit(key, limit, window_seconds)
    if not allowed:
        raise RateLimitedError(
            "Too many requests, slow down",
            details={"retry_after_seconds": retry_after},
            status_code=429,
        )


def reset_all() -> None:
    backend = _backend
    reset = getattr(backend, "reset", None)
    if callable(reset):
        reset()
