import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.api import (
    auth,
    daily_records,
    dashboard,
    events,
    food_items,
    ml_routes,
    planner,
    reports,
    simulator,
)
from backend.app.core.config import get_settings, validate_production_settings
from backend.app.core.logging_config import logger, request_id_ctx
from backend.app.core.security import get_current_user
from backend.app.database.init_db import init_database
from backend.app.database.session import SessionLocal, get_db
from backend.app.ml.forecaster import train_and_evaluate_models
from backend.app.models.entities import DailyRecord, ModelVersion

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_production_settings(settings)
    if settings.SENTRY_DSN:
        try:
            import sentry_sdk
            sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=0.1)
        except Exception:
            logger.warning("SENTRY_DSN is set but sentry-sdk could not be initialized.")
    app.state.model_ready = False
    app.state.startup_error = None
    try:
        init_database(seed_if_empty=settings.is_demo_enabled)
        db = SessionLocal()
        try:
            active = db.query(ModelVersion).filter(ModelVersion.is_active == True).first()
            org1_days = (
                db.query(DailyRecord.service_date)
                .filter(DailyRecord.organization_id == 1)
                .distinct()
                .count()
            )
            if active is None and org1_days >= 21:
                active = train_and_evaluate_models(db, organization_id=1)
            app.state.model_ready = bool(active and active.artifact_path and Path(active.artifact_path).exists())
        finally:
            db.close()
    except Exception as exc:
        logger.exception("Startup initialization failed: %s", exc)
        app.state.model_ready = False
        app.state.startup_error = "Model or database initialization failed."
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="Smart Canteen Food Waste Planner API",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_id_and_logging_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    token = request_id_ctx.set(req_id)
    start = time.monotonic()
    try:
        response = await call_next(request)
        elapsed_ms = round((time.monotonic() - start) * 1000, 1)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if settings.APP_ENV.strip().lower() == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.url.path.startswith("/assets/") and response.status_code == 200:
            response.headers.setdefault("Cache-Control", "public, max-age=31536000, immutable")
        elif response.headers.get("content-type", "").startswith("text/html"):
            response.headers.setdefault("Cache-Control", "no-cache")
        logger.info("%s %s -> %s (%sms)", request.method, request.url.path, response.status_code, elapsed_ms)
        return response
    finally:
        request_id_ctx.reset(token)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    req_id = request_id_ctx.get()
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "error": {
                "code": f"HTTP_{exc.status_code}",
                "message": exc.detail,
                "request_id": req_id,
            },
        },
        headers=exc.headers,
    )


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    req_id = request_id_ctx.get()
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    msg = "An unexpected internal server error occurred. Please check server logs."
    return JSONResponse(
        status_code=500,
        content={
            "detail": msg,
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": msg,
                "request_id": req_id,
            },
        },
    )


@app.get("/health")
def health_check():
    """Liveness probe."""
    return {"status": "healthy", "app": settings.APP_NAME}


@app.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    """Readiness probe: verifies DB connectivity and active ML model availability."""
    db_ok = False
    model_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
        active = db.query(ModelVersion).filter(ModelVersion.is_active == True).first()
        model_ok = active is not None and bool(active.artifact_path) and Path(active.artifact_path).exists()
    except Exception as exc:
        logger.warning("Readiness check failed: %s", exc)

    if not (db_ok and model_ok):
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "database": db_ok,
                "model_ready": model_ok,
                "error": getattr(app.state, "startup_error", None) or "Model not ready",
            },
        )
    return {"status": "ready", "database": True, "model_ready": True}


_auth_dep = [Depends(get_current_user)]
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(dashboard.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)
app.include_router(food_items.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)
app.include_router(daily_records.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)
app.include_router(events.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)
app.include_router(ml_routes.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)
app.include_router(planner.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)
app.include_router(simulator.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)
app.include_router(reports.router, prefix=settings.API_V1_PREFIX, dependencies=_auth_dep)

# Serve built React SPA in production (Docker / single-service deploy)
_DIST_CANDIDATES = [
    Path(__file__).resolve().parents[1] / "static",
    Path(__file__).resolve().parents[2] / "frontend" / "dist",
]
_SPA_DIR = next((p for p in _DIST_CANDIDATES if (p / "index.html").exists()), None)
if _SPA_DIR is not None:
    if (_SPA_DIR / "assets").exists():
        app.mount("/assets", StaticFiles(directory=str(_SPA_DIR / "assets")), name="spa-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path in ("health", "ready", "docs", "openapi.json"):
            raise HTTPException(status_code=404, detail="Not found")
        candidate = _SPA_DIR / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_SPA_DIR / "index.html"))
