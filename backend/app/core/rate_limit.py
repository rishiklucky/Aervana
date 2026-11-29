"""In-memory sliding-window rate limiter for auth and AI endpoint protection."""

from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import Depends, Request, status

from app.core.config import Settings, get_settings
from app.core.exceptions import AervanaException


class SlidingWindowRateLimiter:
    """Thread-safe per-key sliding window rate limiter with bounded bucket pruning."""

    def __init__(self, max_buckets: int = 1024) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._max_buckets = max_buckets
        self._lock = Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        """Enforce sliding window limit for key and prune stale buckets safely."""
        now = monotonic()
        cutoff = now - window_seconds
        with self._lock:
            if key not in self._buckets and len(self._buckets) >= self._max_buckets:
                stale_keys = [
                    k
                    for k, q in self._buckets.items()
                    if not q or q[-1] < cutoff
                ]
                for stale_key in stale_keys:
                    del self._buckets[stale_key]
                if len(self._buckets) >= self._max_buckets:
                    oldest_key = min(
                        self._buckets,
                        key=lambda k: self._buckets[k][-1] if self._buckets[k] else 0.0,
                    )
                    del self._buckets[oldest_key]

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
        """Clear all rate limiter state buckets."""
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def extract_client_ip(request: Request) -> str:
    """Resolve client IP from X-Forwarded-For proxy chain or direct socket host."""
    forwarded_for = (request.headers.get("x-forwarded-for") or "").strip()
    if forwarded_for:
        first_hop = forwarded_for.split(",")[0].strip()
        if first_hop:
            return first_hop
    return request.client.host if request.client else "unknown"


def enforce_auth_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect auth endpoints against brute-force attempts."""
    if settings.environment == "test":
        return
    client_ip = extract_client_ip(request)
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
    client_ip = extract_client_ip(request)
    rate_limiter.check(
        key=f"ai:{client_ip}:{request.url.path}",
        limit=settings.rate_limit_ai_per_minute,
        window_seconds=60,
    )


def enforce_location_search_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect upstream geocoding quota against rapid query bursts."""
    if settings.environment == "test":
        return
    client_ip = extract_client_ip(request)
    rate_limiter.check(
        key=f"geo:{client_ip}:{request.url.path}",
        limit=max(60, settings.rate_limit_ai_per_minute * 3),
        window_seconds=60,
    )


def enforce_write_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Apply baseline write-operation throttling across profile, simulator, and community mutations."""
    if settings.environment == "test":
        return
    client_ip = extract_client_ip(request)
    rate_limiter.check(
        key=f"write:{client_ip}:{request.url.path}",
        limit=max(60, settings.rate_limit_ai_per_minute * 3),
        window_seconds=60,
    )
