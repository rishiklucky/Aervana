"""In-memory sliding-window rate limiter for auth and AI endpoint protection."""

from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import Depends, Request, status

from app.core.config import Settings, get_settings
from app.core.exceptions import AervanaException


class SlidingWindowRateLimiter:
    """Thread-safe per-key sliding window rate limiter."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                raise AervanaException(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Too many requests. Please wait a minute and try again.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def enforce_auth_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect auth endpoints against brute-force attempts."""
    if settings.environment == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(
        key=f"auth:{client_ip}:{request.url.path}",
        limit=settings.rate_limit_auth_per_minute,
        window_seconds=60,
    )


def enforce_ai_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect AI explanation and plan refresh routes against bursts."""
    if settings.environment == "test":
        return
    client_ip = request.client.host if request.client else "unknown"
    rate_limiter.check(
        key=f"ai:{client_ip}:{request.url.path}",
        limit=settings.rate_limit_ai_per_minute,
        window_seconds=60,
    )
