from __future__ import annotations

import os
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)

MAX_API_BODY_BYTES = 16 * 1024  # 16 KB
SCRAPE_RATE_LIMIT = 10          # max requests per window
SCRAPE_WINDOW_SECONDS = 60.0


class InMemoryRateLimiter:
    """Sliding-window per-IP rate limiter for expensive endpoints."""

    def __init__(self, max_requests: int = SCRAPE_RATE_LIMIT, window_seconds: float = SCRAPE_WINDOW_SECONDS):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        self._hits.clear()

    def allow(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
            return False, retry_after
        bucket.append(now)
        return True, 0


scrape_rate_limiter = InMemoryRateLimiter()


def is_demo_mode() -> bool:
    return os.environ.get("DEMO_MODE", "false").strip().lower() in {"1", "true", "yes"}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Enforce JSON Content-Type, 16KB body cap, rate limits, DEMO_MODE, and HTTP security headers."""

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        if is_demo_mode() and (
            (path == "/api/jobs" and request.method == "POST")
            or (path == "/api/jobs/bulk-status" and request.method == "POST")
            or (path.startswith("/api/jobs/") and request.method in {"PATCH", "PUT", "DELETE"})
        ):
            return JSONResponse(
                status_code=403,
                content={"detail": "Read-only public demo mode"},
            )

        if path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH"}:
            content_type = request.headers.get("content-type", "")
            if "application/json" not in content_type.lower():
                return JSONResponse(
                    status_code=415,
                    content={"detail": "Content-Type must be application/json."},
                )

            content_length = request.headers.get("content-length")
            if content_length and content_length.isdigit() and int(content_length) > MAX_API_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request payload exceeds 16KB limit."},
                )

            body = await request.body()
            if len(body) > MAX_API_BODY_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request payload exceeds 16KB limit."},
                )

        if path == "/api/scrape" and request.method == "POST":
            client_ip = request.client.host if request.client else "unknown"
            allowed, retry_after = scrape_rate_limiter.allow(client_ip)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry_after)},
                    content={"detail": f"Rate limit exceeded. Retry in {retry_after}s."},
                )

        response = await call_next(request)
        response.headers["Content-Security-Policy"] = CSP_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store" if path.startswith("/api/") else "public, max-age=300"
        return response
