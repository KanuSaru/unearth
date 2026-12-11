"""Per-IP rate limiting and a daily cap on Claude calls, both in memory.

With a single Uvicorn worker (as deployed) that's enough; several workers or
servers would need a shared store such as Redis.
"""

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

from fastapi import HTTPException, Request, status

from app.config import settings


class RateLimiter:
    """Per-key request counter with a sliding window."""

    CLEANUP_EVERY = 60.0  # seconds between sweeps of idle keys

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._windows: dict[str, int] = {}
        self._lock = threading.Lock()
        self._last_cleanup = time.monotonic()

    def hit(self, key: str, limit: int, window_seconds: int) -> int:
        """Records a request. Returns 0 if allowed, else the seconds to wait."""
        now = time.monotonic()
        with self._lock:
            if now - self._last_cleanup > self.CLEANUP_EVERY:
                self._forget_idle(now)
            hits = self._hits[key]
            self._windows[key] = window_seconds
            while hits and hits[0] <= now - window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return max(1, int(hits[0] + window_seconds - now) + 1)
            hits.append(now)
            return 0

    def _forget_idle(self, now: float) -> None:
        """Drops keys whose latest request has left their window."""
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= now - self._windows.get(k, 0)]:
            del self._hits[key]
            self._windows.pop(key, None)
        self._last_cleanup = now

    def __len__(self) -> int:
        return len(self._hits)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
            self._windows.clear()


class DailyBudget:
    """Counts Claude calls per UTC day, for the whole server."""

    def __init__(self) -> None:
        self._day = ""
        self._count = 0
        self._lock = threading.Lock()

    def take(self, limit: int) -> bool:
        """Spends one call. False when today's budget is used up (limit 0 = no cap)."""
        today = datetime.now(timezone.utc).date().isoformat()
        with self._lock:
            if today != self._day:
                self._day, self._count = today, 0
            if limit and self._count >= limit:
                return False
            self._count += 1
            return True

    def reset(self) -> None:
        with self._lock:
            self._day, self._count = "", 0


limiter = RateLimiter()
daily_budget = DailyBudget()


def client_ip(request: Request) -> str:
    """The client's IP, as seen by the last trusted proxy.

    Each proxy appends the address it received the request from to
    X-Forwarded-For, so with TRUSTED_PROXY_HOPS = N the client is the N-th
    entry from the right; entries further left can be forged by the client.
    """
    hops = settings.proxy_hops
    if hops > 0:
        header = ",".join(request.headers.getlist("x-forwarded-for"))
        entries = [e.strip() for e in header.split(",") if e.strip()]
        if len(entries) >= hops:
            return entries[-hops]
    return request.client.host if request.client else "unknown"


def check_rate_limit(request: Request) -> None:
    """FastAPI dependency: 429 when this IP made too many analyses (short window or 24 h)."""
    if not settings.rate_limit_enabled:
        return
    ip = client_ip(request)
    retry_after = limiter.hit(f"{request.url.path}:{ip}", settings.rate_limit_requests, settings.rate_limit_window_seconds)
    if not retry_after:
        retry_after = limiter.hit(f"day:{ip}", settings.daily_requests_per_ip, 24 * 3600)
    if retry_after:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="too_many_requests",
            headers={"Retry-After": str(retry_after)},
        )
