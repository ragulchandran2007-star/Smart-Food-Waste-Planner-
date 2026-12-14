import uuid
from datetime import date, datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session, joinedload

from backend.app.core.config import get_settings
from backend.app.core.logging_config import logger
from backend.app.core.rate_limit import rate_limit_train, rate_limit_upload
from backend.app.core.security import get_current_user, require_manager

settings = get_settings()
from backend.app.database.session import SessionLocal, get_db
from backend.app.ml.censoring import evaluate_censoring_strategies
from backend.app.ml.forecaster import (
    generate_forecasts_for_date,
    get_data_honesty_status,
    score_mentor_holdout_csv,
    train_and_evaluate_models,
)
from backend.app.models.entities import FoodItem, ModelVersion, Prediction, TrainingJob, User
from backend.app.schemas.schemas import (
    ForecastRequest,
    ModelVersionOut,
    PredictionOut,
    TrainModelRequest,
)

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


def _run_training_background(job_id: str, censoring_strategy: str, organization_id: int) -> None:
    db = SessionLocal()
    try:
        job = db.query(TrainingJob).filter(TrainingJob.id == job_id).first()
        if job:
            job.status = "running"
            db.commit()
        mv = train_and_evaluate_models(db, censoring_strategy=censoring_strategy, organization_id=organization_id)
        if job:
            job.status = "completed"
            job.model_version_id = mv.id
            job.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.commit()
    except Exception:
        logger.exception("Background training job %s failed", job_id)
        job = db.query(TrainingJob).filter(TrainingJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = "Model training failed. Check server logs for details."
            job.finished_at = datetime.now(timezone.utc).replace(tzinfo=None)
            db.commit()
    finally:
        db.close()


@router.post("/train", response_model=ModelVersionOut, dependencies=[Depends(rate_limit_train)])
def train_model_endpoint(
    payload: TrainModelRequest,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    try:
        mv = train_and_evaluate_models(db, censoring_strategy=payload.censoring_strategy, organization_id=manager.organization_id)
        return (
            db.query(ModelVersion)
            .options(joinedload(ModelVersion.metrics))
            .filter(ModelVersion.id == mv.id)
            .first()
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/train/async", dependencies=[Depends(rate_limit_train)])
def train_model_async_endpoint(
    payload: TrainModelRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    """Launch model training as a background job and poll status via /ml/train/jobs/{job_id}."""
    org_id = manager.organization_id
    in_flight = (
        db.query(TrainingJob)
        .filter(TrainingJob.organization_id == org_id, TrainingJob.status.in_(["queued", "running"]))
        .first()
    )
    if in_flight:
        raise HTTPException(
            status_code=409,
            detail=f"A model training job ({in_flight.id}) is already {in_flight.status}.",
        )
    job_id = uuid.uuid4().hex[:12]
    job = TrainingJob(id=job_id, organization_id=org_id, censoring_strategy=payload.censoring_strategy, status="queued")
    db.add(job)
    db.commit()
    background_tasks.add_task(_run_training_background, job_id, payload.censoring_strategy, org_id)
    return {"job_id": job_id, "status": "queued", "censoring_strategy": payload.censoring_strategy}


@router.get("/train/jobs/{job_id}")
def get_training_job_status(job_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    job = db.query(TrainingJob).filter(TrainingJob.id == job_id, TrainingJob.organization_id == current_user.organization_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Training job not found.")
    return {
        "job_id": job.id,
        "status": job.status,
        "censoring_strategy": job.censoring_strategy,
        "model_version_id": job.model_version_id,
        "error_message": job.error_message,
        "started_at": job.started_at.isoformat(),
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
    }


@router.get("/models/active", response_model=Optional[ModelVersionOut])
def get_active_model(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return (
        db.query(ModelVersion)
        .options(joinedload(ModelVersion.metrics))
        .filter(ModelVersion.organization_id == current_user.organization_id, ModelVersion.is_active == True)
        .order_by(ModelVersion.trained_at.desc())
        .first()
    )


@router.get("/models/history", response_model=List[ModelVersionOut])
def list_model_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return (
        db.query(ModelVersion)
        .options(joinedload(ModelVersion.metrics))
        .filter(ModelVersion.organization_id == current_user.organization_id)
        .order_by(ModelVersion.trained_at.desc())
        .limit(20)
        .all()
    )


@router.post("/forecast", response_model=List[PredictionOut])
def generate_forecast_endpoint(
    payload: ForecastRequest,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    try:
        preds = generate_forecasts_for_date(
            db,
            target_date=payload.target_date,
            meal_slot=payload.meal_slot,
            item_ids=payload.item_ids,
            organization_id=org_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    item_map = {it.id: it for it in db.query(FoodItem).filter(FoodItem.organization_id == org_id).all()}
    return [
        PredictionOut(
            id=p.id,
            model_version_id=p.model_version_id,
            target_date=p.target_date,
            meal_slot=p.meal_slot,
            item_id=p.item_id,
            item_name=item_map[p.item_id].name if p.item_id in item_map else None,
            item_code=item_map[p.item_id].item_code if p.item_id in item_map else None,
            predicted_demand=p.predicted_demand,
            lower_bound=p.lower_bound,
            upper_bound=p.upper_bound,
            uncertainty_method=p.uncertainty_method,
            censoring_warning=p.censoring_warning,
            censoring_note=p.censoring_note,
            event_flag_used=p.event_flag_used,
            created_at=p.created_at,
        )
        for p in preds
    ]


@router.get("/forecasts", response_model=List[PredictionOut])
def list_forecasts(
    target_date: Optional[date] = None,
    meal_slot: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = (
        db.query(Prediction, FoodItem)
        .join(FoodItem, Prediction.item_id == FoodItem.id)
        .filter(Prediction.organization_id == current_user.organization_id)
    )
    if target_date:
        q = q.filter(Prediction.target_date == target_date)
    if meal_slot:
        q = q.filter(Prediction.meal_slot == meal_slot)
    rows = q.order_by(Prediction.target_date.desc(), Prediction.item_id.asc()).limit(100).all()
    return [
        PredictionOut(
            id=p.id,
            model_version_id=p.model_version_id,
            target_date=p.target_date,
            meal_slot=p.meal_slot,
            item_id=p.item_id,
            item_name=it.name,
            item_code=it.item_code,
            predicted_demand=p.predicted_demand,
            lower_bound=p.lower_bound,
            upper_bound=p.upper_bound,
            uncertainty_method=p.uncertainty_method,
            censoring_warning=p.censoring_warning,
            censoring_note=p.censoring_note,
            event_flag_used=p.event_flag_used,
            created_at=p.created_at,
        )
        for p, it in rows
    ]


@router.post("/mentor-holdout", dependencies=[Depends(rate_limit_upload)])
async def mentor_holdout_score(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are permitted.")
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")
        chunks.append(chunk)
    content = b"".join(chunks)
    try:
        return score_mentor_holdout_csv(db, content, organization_id=manager.organization_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid CSV format or missing required columns.")


@router.get("/censoring-comparison")
def get_censoring_comparison():
    df = evaluate_censoring_strategies()
    return df.to_dict(orient="records")


@router.get("/data-status")
def get_ml_data_status(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_data_honesty_status(db, organization_id=current_user.organization_id)
