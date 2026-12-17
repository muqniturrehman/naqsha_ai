"""Tiny per-IP sliding-window rate limiter.

In-memory; resets when the process restarts.  Enough to protect our API
credits during the demo; not a fortress.  Documented upgrade path in
decisions.md: move to Redis + token bucket when we serve more than one
instance.
"""
from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request

from .errors import APIError


class RateLimiter:
    def __init__(self, max_requests: int = 5, window_s: float = 60.0):
        self.max = max_requests
        self.window_s = window_s
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, ip: str) -> None:
        now = time.monotonic()
        dq = self._hits[ip]
        # Trim old entries.
        while dq and (now - dq[0]) > self.window_s:
            dq.popleft()
        if len(dq) >= self.max:
            retry_in = int(self.window_s - (now - dq[0])) + 1
            raise APIError(
                code="rate_limited",
                message=f"too many requests — try again in {retry_in}s",
                status_code=429,
                details={"limit": self.max, "window_s": self.window_s,
                         "retry_after_s": retry_in},
            )
        dq.append(now)

    def reset(self) -> None:
        self._hits.clear()


# Shared instance for the /plans/generate endpoint — slow, expensive.
_generate_limiter = RateLimiter(max_requests=5, window_s=60.0)
# Shared instance for the other AI endpoints (nl-edit, suggest, explain) —
# cheaper per call but still LLM-backed and worth guarding in demo.
_ai_limiter = RateLimiter(max_requests=30, window_s=60.0)


def generate_limiter_check(request: Request) -> None:
    """FastAPI dependency: raises if the caller is over the limit."""
    ip = request.client.host if request.client else "unknown"
    _generate_limiter.check(ip)


def ai_limiter_check(request: Request) -> None:
    """Rate limit for the lighter AI endpoints."""
    ip = request.client.host if request.client else "unknown"
    _ai_limiter.check(ip)


def reset_generate_limiter() -> None:
    _generate_limiter.reset()
    _ai_limiter.reset()
