from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.api import (
    daily_records,
    dashboard,
    events,
    food_items,
    ml_routes,
    planner,
    reports,
    simulator,
)
from backend.app.core.config import get_settings
from backend.app.database.init_db import init_database
from backend.app.database.session import SessionLocal
from backend.app.ml.forecaster import train_and_evaluate_models
from backend.app.models.entities import ModelVersion

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database(seed_if_empty=True)
    # Ensure at least one trained model exists on first boot so forecasts/planner work immediately
    db = SessionLocal()
    try:
        if db.query(ModelVersion).filter(ModelVersion.is_active == True).count() == 0:
            try:
                train_and_evaluate_models(db)
            except Exception:
                pass
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Cybernaut ML-05 Smart Canteen Food Waste Planner API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    # Never expose internal stack traces to the frontend
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected internal server error occurred. Please check server logs."},
    )


@app.get("/health")
def health_check():
    return {"status": "healthy", "app": settings.APP_NAME}


app.include_router(dashboard.router, prefix=settings.API_V1_PREFIX)
app.include_router(food_items.router, prefix=settings.API_V1_PREFIX)
app.include_router(daily_records.router, prefix=settings.API_V1_PREFIX)
app.include_router(events.router, prefix=settings.API_V1_PREFIX)
app.include_router(ml_routes.router, prefix=settings.API_V1_PREFIX)
app.include_router(planner.router, prefix=settings.API_V1_PREFIX)
app.include_router(simulator.router, prefix=settings.API_V1_PREFIX)
app.include_router(reports.router, prefix=settings.API_V1_PREFIX)
