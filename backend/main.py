"""FastAPI application entrypoint for Prodapt backend."""

from __future__ import annotations

from collections import deque
from contextlib import asynccontextmanager
import logging
import os
import threading
import time

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv()

from app.config.config import settings, validate_production_configuration  # noqa: E402

logger = logging.getLogger(__name__)


def _parse_allowed_origins() -> list[str]:
    raw = (
        os.getenv("CORS_ORIGINS")
        or settings.CORS_ORIGINS
        or os.getenv("FRONTEND_ORIGIN")
        or str(settings.FRONTEND_ORIGIN)
    )
    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    if not origins:
        origins = ["http://localhost:5173"]
    if settings.ENVIRONMENT.strip().lower() != "production":
        expanded: list[str] = []
        for origin in origins:
            if origin not in expanded:
                expanded.append(origin)
            if "://localhost" in origin:
                alt = origin.replace("://localhost", "://127.0.0.1", 1)
                if alt not in expanded:
                    expanded.append(alt)
            elif "://127.0.0.1" in origin:
                alt = origin.replace("://127.0.0.1", "://localhost", 1)
                if alt not in expanded:
                    expanded.append(alt)
        return expanded
    return origins


def _init_sentry() -> bool:
    """Initialize Sentry error monitoring when SENTRY_DSN is configured."""
    if not settings.SENTRY_DSN:
        return False
    try:
        import sentry_sdk

        sentry_sdk.init(
            dsn=str(settings.SENTRY_DSN),
            environment=settings.ENVIRONMENT.strip().lower(),
            traces_sample_rate=0.1,
            send_default_pii=False,
        )
        logger.info("Sentry SDK initialized for environment=%s", settings.ENVIRONMENT)
        return True
    except Exception as exc:
        logger.warning("Failed to initialize Sentry SDK: %s", type(exc).__name__)
        return False


_init_sentry()

is_production = settings.ENVIRONMENT.strip().lower() == "production"


@asynccontextmanager
async def _app_lifespan(_app: FastAPI):
    warnings = validate_production_configuration(settings, _parse_allowed_origins())
    for w in warnings:
        logger.warning("Production configuration notice: %s", w)
    yield


app = FastAPI(
    title="Prodapt API",
    version="0.1.0",
    debug=bool(settings.DEBUG and not is_production),
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    lifespan=_app_lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_allowed_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


_UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_PUBLIC_RATE_LIMITS: dict[str, tuple[int, int]] = {
    "/api/auth/login": (60, 60),
    "/api/auth/register": (40, 60),
    "/api/auth/forgot-password": (20, 60),
    "/api/auth/reset-password": (20, 60),
    "/api/public/contact": (20, 60),
}
_rate_limit_lock = threading.Lock()
_rate_limit_buckets: dict[tuple[str, str], deque[float]] = {}


def reset_rate_limit_buckets() -> None:
    """Clear in-memory rate limit counters (primarily for automated tests)."""
    with _rate_limit_lock:
        _rate_limit_buckets.clear()


def _check_public_rate_limit(request: Request) -> int | None:
    """Return Retry-After seconds when client exceeds rate limit on sensitive public routes."""
    if not settings.RATE_LIMIT_ENABLED or request.method != "POST":
        return None
    rule = _PUBLIC_RATE_LIMITS.get(request.url.path)
    if rule is None:
        return None
    max_requests, window_seconds = rule
    forwarded_for = (request.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
    client_ip = forwarded_for or (request.client.host if request.client else "unknown")
    key = (client_ip, request.url.path)
    now = time.monotonic()
    cutoff = now - window_seconds
    with _rate_limit_lock:
        bucket = _rate_limit_buckets.setdefault(key, deque())
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= max_requests:
            retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
            return retry_after
        bucket.append(now)
    return None


def _is_trusted_csrf_origin(origin_or_referer: str, request: Request) -> bool:
    from urllib.parse import urlparse

    parsed = urlparse(origin_or_referer)
    if not parsed.scheme or not parsed.netloc:
        return False
    normalized = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
    if normalized in {o.lower() for o in _parse_allowed_origins()}:
        return True
    host_header = (request.headers.get("host") or "").strip().lower()
    return bool(host_header and parsed.netloc.lower() == host_header)


@app.middleware("http")
async def csrf_and_security_headers(request: Request, call_next):
    retry_after = _check_public_rate_limit(request)
    if retry_after is not None:
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests. Please wait before trying again."},
            headers={"Retry-After": str(retry_after)},
        )

    has_auth_cookie = bool(
        request.cookies.get(settings.AUTH_COOKIE_NAME)
        or request.cookies.get(settings.AUTH_REFRESH_COOKIE_NAME)
    )
    has_bearer = request.headers.get("Authorization", "").strip().lower().startswith("bearer ")
    if request.method in _UNSAFE_METHODS and has_auth_cookie and not has_bearer:
        sec_fetch_site = (request.headers.get("Sec-Fetch-Site") or "").strip().lower()
        if sec_fetch_site == "cross-site":
            return JSONResponse(
                status_code=403,
                content={"detail": "Cross-site request blocked by CSRF policy."},
            )
        origin = (request.headers.get("Origin") or "").strip()
        if origin and not _is_trusted_csrf_origin(origin, request):
            return JSONResponse(
                status_code=403,
                content={"detail": "Untrusted request origin blocked by CSRF policy."},
            )

    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled application error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error."},
    )


from app.api import router  # noqa: E402

app.include_router(router)
