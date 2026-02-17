"""Custom middleware stack for production-grade error handling, logging, and security."""
import time
import logging
import traceback
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware

logger = logging.getLogger("coinbot.middleware")


# ===== Global Error Handler =====

async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch all unhandled exceptions and return a structured JSON response."""
    logger.error(
        f"Unhandled exception on {request.method} {request.url.path}: {exc}\n"
        f"{traceback.format_exc()}"
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "internal_server_error",
            "message": "서버 내부 오류가 발생했습니다",
            "path": request.url.path,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


async def http_exception_handler(request: Request, exc) -> JSONResponse:
    """Format HTTPException responses consistently."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "http_error",
            "message": exc.detail,
            "status_code": exc.status_code,
            "path": request.url.path,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


async def validation_exception_handler(request: Request, exc) -> JSONResponse:
    """Format Pydantic validation errors."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "validation_error",
            "message": "입력 데이터가 올바르지 않습니다",
            "details": exc.errors() if hasattr(exc, "errors") else str(exc),
            "path": request.url.path,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


# ===== Request Logging Middleware =====

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log all requests with timing, status code, and user info."""

    async def dispatch(self, request: Request, call_next):
        start_time = time.perf_counter()
        request_id = f"{time.time_ns()}"

        # Extract user info from token if present
        user_info = "anonymous"
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            user_info = "authenticated"

        try:
            response = await call_next(request)
        except Exception as exc:
            duration = (time.perf_counter() - start_time) * 1000
            logger.error(
                f"[{request_id}] {request.method} {request.url.path} "
                f"FAILED ({duration:.1f}ms) user={user_info} error={exc}"
            )
            raise

        duration = (time.perf_counter() - start_time) * 1000
        log_fn = logger.info if response.status_code < 400 else logger.warning
        log_fn(
            f"[{request_id}] {request.method} {request.url.path} "
            f"{response.status_code} ({duration:.1f}ms) user={user_info}"
        )

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time"] = f"{duration:.1f}ms"
        return response


# ===== Rate Limiting Middleware =====

class RateLimitMiddleware(BaseHTTPMiddleware):
    """Token-bucket rate limiter per client IP.

    Defaults:
        - General: 60 requests/minute
        - Auth endpoints: 10 requests/minute
        - Market data: 120 requests/minute
    """

    def __init__(self, app, default_rpm: int = 60):
        super().__init__(app)
        self.default_rpm = default_rpm
        self.buckets: dict[str, list] = defaultdict(list)
        self.route_limits = {
            "/api/auth/login": 10,
            "/api/auth/register": 5,
            "/api/market/": 120,
        }

    def _get_limit(self, path: str) -> int:
        for prefix, limit in self.route_limits.items():
            if path.startswith(prefix):
                return limit
        return self.default_rpm

    def _cleanup_bucket(self, bucket: list, window: float) -> list:
        now = time.time()
        return [t for t in bucket if now - t < window]

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path
        limit = self._get_limit(path)
        window = 60.0  # 1 minute window

        bucket_key = f"{client_ip}:{path.split('/')[2] if len(path.split('/')) > 2 else 'root'}"
        self.buckets[bucket_key] = self._cleanup_bucket(self.buckets[bucket_key], window)

        if len(self.buckets[bucket_key]) >= limit:
            logger.warning(f"Rate limit exceeded: {client_ip} on {path} ({limit}/min)")
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "rate_limit_exceeded",
                    "message": f"요청 한도를 초과했습니다 ({limit}회/분)",
                    "retry_after": 60,
                },
                headers={"Retry-After": "60"},
            )

        self.buckets[bucket_key].append(time.time())
        return await call_next(request)


# ===== Security Headers Middleware =====

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store"
        return response


# ===== Setup Function =====

def setup_middleware(app: FastAPI):
    """Register all middleware in correct order (outermost first)."""
    from fastapi.exceptions import RequestValidationError
    from starlette.exceptions import HTTPException as StarletteHTTPException

    # Exception handlers
    app.add_exception_handler(Exception, global_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)

    # Middleware (order matters: last added = outermost)
    app.add_middleware(GZipMiddleware, minimum_size=1000)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RateLimitMiddleware, default_rpm=60)
    app.add_middleware(RequestLoggingMiddleware)
