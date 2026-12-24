"""FastAPI application entry point for ProtocolPilot."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .db import SessionLocal, init_db
from .logging_setup import configure_logging
from .observability import REQUEST_COUNT, REQUEST_LATENCY, prometheus_text
from .queue import get_event_queue
from .rate_limit import client_key, limiter
from .routers import agents as agents_router
from .routers import auth as auth_router
from .routers import metrics as metrics_router
from .routers import operations as operations_router
from .routers import protocols as protocols_router
from .services.pdf import find_tesseract
from .services.seed import seed_demo_data

settings = get_settings()
configure_logging()
logger = logging.getLogger("protocolpilot.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables and seed synthetic demo data on first start."""
    init_db()
    if settings.auto_seed:
        with SessionLocal() as db:
            seeded = seed_demo_data(db)
            if seeded:
                logger.info("demo_seed_complete", extra={"protocols": len(seeded)})
    logger.info(
        "api_started",
        extra={
            "env": settings.app_env,
            "database": "postgresql" if settings.is_postgres else "sqlite",
            "queue": get_event_queue().mode,
            "llm_provider": settings.llm_provider,
        },
    )
    yield
    logger.info("api_stopped")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "ProtocolPilot turns synthetic clinical trial protocol PDFs into cited rules, "
        "a site checklist, synthetic patient screening, amendment diffs, and an audit trail. "
        "Synthetic data only."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Response-Time-Ms"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Add a request ID, timing headers, structured logs, and Prometheus counts."""
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    started = time.perf_counter()
    status_code = 500
    if request.url.path not in ("/health", "/metrics"):
        limit = get_settings().rate_limit_per_minute
        key = client_key(request.headers, request.client.host if request.client else None)
        allowed, remaining, retry_after = limiter.check(key, limit)
        if not allowed:
            body = {"detail": "Too many requests. Please slow down and try again shortly."}
            response = JSONResponse(status_code=429, content=body, headers={"Retry-After": str(retry_after)})
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Response-Time-Ms"] = f"{(time.perf_counter() - started) * 1000:.2f}"
            response.headers["X-RateLimit-Limit"] = str(limit)
            response.headers["X-RateLimit-Remaining"] = "0"
            logger.info("rate_limited", extra={"request_id": request_id, "path": request.url.path})
            REQUEST_COUNT.labels(method=request.method, status="429").inc()
            return response
    else:
        remaining = None
        limit = None
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception:
        latency_ms = (time.perf_counter() - started) * 1000
        logger.exception("http_request_failed", extra={"request_id": request_id, "method": request.method, "path": request.url.path, "latency_ms": round(latency_ms, 2)})
        REQUEST_COUNT.labels(method=request.method, status="500").inc()
        REQUEST_LATENCY.observe(latency_ms)
        raise
    latency_ms = (time.perf_counter() - started) * 1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-Ms"] = f"{latency_ms:.2f}"
    if remaining is not None and limit is not None:
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
    if request.url.path not in ("/metrics", "/health"):
        logger.info(
            "http_request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status": status_code,
                "latency_ms": round(latency_ms, 2),
            },
        )
        REQUEST_COUNT.labels(method=request.method, status=str(status_code)).inc()
        REQUEST_LATENCY.observe(latency_ms)
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Return a safe error body without a stack trace."""
    logger.exception("unhandled_error", extra={"path": request.url.path})
    return JSONResponse(
        status_code=500,
        content={"detail": "Unexpected server error. Check the API logs for this request."},
    )


app.include_router(protocols_router.router)
app.include_router(auth_router.router)
app.include_router(operations_router.router)
app.include_router(agents_router.router)
app.include_router(metrics_router.router)


@app.get("/", tags=["system"])
def root() -> dict:
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
        "metrics": "/metrics",
        "note": "Synthetic data only. Not for clinical use.",
    }


@app.get("/health", tags=["system"])
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "database": "postgresql" if settings.is_postgres else "sqlite",
        "queue": get_event_queue().mode,
        "llm_provider": settings.llm_provider,
        "vector_store": "pgvector" if settings.is_postgres else "sqlite-cosine",
        "auth": "demo roles + signed token",
        "ocr": "tesseract" if find_tesseract() else "text-only",
    }


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics() -> Response:
    return Response(content=prometheus_text(), media_type="text/plain; version=0.0.4; charset=utf-8")
