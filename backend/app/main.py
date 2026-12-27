"""
Enterprise FastAPI Application Entrypoint.
Complies with BACKEND_SYSTEM_DESIGN.md (backend-skill quality standards).
Official Platform: حجت الاسلام دکتر زنجیرزن حسینی
"""
import logging
import sys
from contextlib import asynccontextmanager

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.exceptions import AppException, app_exception_handler
from backend.app.core.rate_limiter import RateLimitMiddleware
from backend.app.api.v1.router import api_router
from backend.app.models.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio
    # Initialize SQLite/PostgreSQL tables on startup with fail-fast validation in production
    try:
        await init_db()
        print("[INFO] Database tables initialized successfully.")
    except RuntimeError as e:
        print(f"[FATAL] Critical startup configuration failure: {e}")
        raise e
    except Exception as e:
        if settings.ENVIRONMENT == "production":
            print(f"[FATAL] Production database initialization failed: {e}")
            raise e
        print(f"[WARNING] Note on database init: {e}")

    reconciler_task = None
    outbox_task = None
    if not settings.TESTING:
        if getattr(settings, "ENABLE_PAYMENT_RECONCILER", False):
            from backend.app.core.worker import run_payment_reconciliation_loop

            reconciler_task = asyncio.create_task(
                run_payment_reconciliation_loop(
                    poll_interval_seconds=float(getattr(settings, "PAYMENT_RECONCILE_INTERVAL_SECONDS", 60))
                )
            )
            print("[INFO] In-process payment reconciliation loop started.")
        if getattr(settings, "ENABLE_OUTBOX_RELAY", False):
            from backend.app.core.worker import run_outbox_relay_loop

            outbox_task = asyncio.create_task(
                run_outbox_relay_loop(
                    poll_interval_seconds=float(getattr(settings, "OUTBOX_RELAY_INTERVAL_SECONDS", 5))
                )
            )
            print("[INFO] In-process outbox relay loop started.")
    try:
        yield
    finally:
        for bg_task in (reconciler_task, outbox_task):
            if bg_task is not None:
                bg_task.cancel()
                try:
                    await bg_task
                except asyncio.CancelledError:
                    pass


app = FastAPI(
    title="Academic and Wisdom Platform of حجت الاسلام دکتر زنجیرزن حسینی",
    version=settings.VERSION,
    description="""
## Enterprise Scholarly Publishing and Audio Discourse Platform of حجت الاسلام دکتر زنجیرزن حسینی

Architected adhering to core **backend-skill** engineering principles and 4 quality engines:
* **Security Guardian:** JWT bearer authentication, argon2/bcrypt password hashing, and DRM-protected signed media stream tokens.
* **Simplicity Governor:** Robust modular architecture powered by SQLAlchemy ORM with ACID transaction integrity.
* **Performance Engine:** Pure async runtime, HTTP Range requests for seamless audio seeking, and low-latency caching.
* **Reliability Engine:** Centralized AppException handling, structured observability, and system health telemetry.
    """,
    openapi_url=None if settings.ENVIRONMENT == "production" else f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if settings.ENVIRONMENT == "production" else "/docs",
    redoc_url=None if settings.ENVIRONMENT == "production" else "/redoc",
    lifespan=lifespan,
)

# Exception handlers
app.add_exception_handler(AppException, app_exception_handler)

from backend.app.core.queue import QueueUnavailableError


@app.exception_handler(QueueUnavailableError)
async def queue_unavailable_handler(request: Request, exc: QueueUnavailableError):
    return JSONResponse(
        status_code=503,
        content={
            "success": False,
            "error_code": "QUEUE_UNAVAILABLE",
            "message": "سرویس صف پردازش در دسترس نیست.",
            "detail": str(exc) or "سرویس صف پردازش در دسترس نیست.",
            "path": str(request.url.path),
        },
    )

from starlette.exceptions import HTTPException as StarletteHTTPException
@app.exception_handler(404)
async def custom_404_handler(request: Request, exc: Exception):
    detail = getattr(exc, "detail", "مسیر یا منبع درخواستی در سامانه یافت نشد.")
    msg = detail if detail and detail != "Not Found" else "مسیر یا منبع درخواستی در سامانه یافت نشد."
    headers = getattr(exc, "headers", None)
    return JSONResponse(
        status_code=404,
        headers=headers,
        content={
            "success": False,
            "error_code": "NOT_FOUND",
            "message": msg,
            "detail": msg,
            "path": str(request.url.path),
        },
    )

@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logging.getLogger("platform.main").exception(
        "Unhandled server error on %s %s", request.method, request.url.path, exc_info=exc
    )
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error_code": "INTERNAL_SERVER_ERROR",
            "message": "خطای داخلی سرور رخ داد. لطفاً مجدداً تلاش فرمایید.",
            "detail": "خطای داخلی سرور رخ داد. لطفاً مجدداً تلاش فرمایید.",
            "path": str(request.url.path),
        },
    )

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), geolocation=(), payment=()"
        if settings.ENVIRONMENT == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


# Security Headers Middleware
app.add_middleware(SecurityHeadersMiddleware)

# Security Guardian: Sliding Window Rate Limiter
app.add_middleware(RateLimitMiddleware, default_limit=300, window_seconds=60)

# Static Files Mount for Uploads & Media
import posixpath
import re
from urllib.parse import unquote

from fastapi.staticfiles import StaticFiles
from pathlib import Path

static_dir = Path(__file__).resolve().parent / "static"


@app.middleware("http")
async def block_private_static_index_files(request: Request, call_next):
    from backend.app.core.file_validation import BLOCKED_PUBLIC_SERVE_EXTENSIONS

    raw_path = unquote(request.url.path)
    collapsed = re.sub(r"/+", "/", raw_path)
    norm_path = posixpath.normpath(collapsed).lower()
    is_public_upload = norm_path.startswith("/static/uploads/public/") and not norm_path.endswith(".json")
    if (norm_path == "/static/uploads" or norm_path.startswith("/static/uploads/")) and not is_public_upload:
        return JSONResponse(
            status_code=403,
            content={"detail": "دسترسی مستقیم عمومی به فایل‌های آپلودشده مجاز نیست."},
        )
    if is_public_upload:
        _, ext = posixpath.splitext(norm_path)
        if ext in BLOCKED_PUBLIC_SERVE_EXTENSIONS:
            return JSONResponse(
                status_code=403,
                content={"detail": "سرو این نوع فایل از مسیر آپلود عمومی مجاز نیست."},
            )
    if norm_path.startswith("/static/") and (norm_path.endswith(".json") or "media_transcripts_index" in norm_path):
        return JSONResponse(status_code=403, content={"detail": "دسترسی مستقیم به فایل‌های ایندکس خصوصی مجاز نیست."})
    response = await call_next(request)
    if norm_path.startswith("/static/uploads/"):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'none'; sandbox"
        if norm_path.endswith(".pdf"):
            response.headers["Content-Disposition"] = "attachment"
    return response


if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# CORS Configuration (registered last so CORSMiddleware is OUTERMOST and wraps errors/responses)
cors_origins = settings.ALLOWED_ORIGINS if settings.ENVIRONMENT == "production" else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Unified API v1 Router
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.get("/", tags=["System Health & Overview"])
def root():
    """
    Health check and platform status endpoint.
    """
    return {
        "status": "healthy",
        "service": "پایگاه علمی و معرفتی حجت الاسلام دکتر زنجیرزن حسینی",
        "scholar_name": settings.SCHOLAR_NAME_FA,
        "version": settings.VERSION,
        "swagger_documentation": "/docs",
        "redoc_documentation": "/redoc",
        "api_v1_prefix": settings.API_V1_STR,
        "quality_engines": [
            "1. Security Guardian (JWT + DRM Stream Shield)",
            "2. Simplicity Governor (Async SQLAlchemy + Modular Monolith)",
            "3. Performance Engine (Async I/O + Audio Range Chunks)",
            "4. Reliability Engine (ACID Transactions + Structured Exceptions)"
        ]
    }
