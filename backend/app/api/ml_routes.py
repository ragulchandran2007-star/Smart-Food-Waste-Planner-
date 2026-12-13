import json
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session, joinedload

from backend.app.database.session import get_db
from backend.app.ml.censoring import evaluate_censoring_strategies
from backend.app.ml.forecaster import (
    generate_forecasts_for_date,
    score_mentor_holdout_csv,
    train_and_evaluate_models,
)
from backend.app.models.entities import FoodItem, ModelVersion, Prediction
from backend.app.schemas.schemas import (
    ForecastRequest,
    ModelVersionOut,
    PredictionOut,
    TrainModelRequest,
)

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.post("/train", response_model=ModelVersionOut)
def train_model_endpoint(payload: TrainModelRequest, db: Session = Depends(get_db)):
    try:
        mv = train_and_evaluate_models(db, censoring_strategy=payload.censoring_strategy)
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


@router.get("/models/active", response_model=Optional[ModelVersionOut])
def get_active_model(db: Session = Depends(get_db)):
    mv = (
        db.query(ModelVersion)
        .options(joinedload(ModelVersion.metrics))
        .filter(ModelVersion.is_active == True)
        .order_by(ModelVersion.trained_at.desc())
        .first()
    )
    return mv


@router.get("/models/history", response_model=List[ModelVersionOut])
def list_model_history(db: Session = Depends(get_db)):
    return (
        db.query(ModelVersion)
        .options(joinedload(ModelVersion.metrics))
        .order_by(ModelVersion.trained_at.desc())
        .limit(20)
        .all()
    )


@router.post("/forecast", response_model=List[PredictionOut])
def generate_forecast_endpoint(payload: ForecastRequest, db: Session = Depends(get_db)):
    try:
        preds = generate_forecasts_for_date(
            db,
            target_date=payload.target_date,
            meal_slot=payload.meal_slot,
            item_ids=payload.item_ids,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    item_map = {it.id: it for it in db.query(FoodItem).all()}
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
):
    q = db.query(Prediction, FoodItem).join(FoodItem, Prediction.item_id == FoodItem.id)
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


@router.post("/mentor-holdout")
async def mentor_holdout_score(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are permitted.")
    content = await file.read()
    try:
        return score_mentor_holdout_csv(db, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/censoring-comparison")
def get_censoring_comparison():
    df = evaluate_censoring_strategies()
    return df.to_dict(orient="records")
