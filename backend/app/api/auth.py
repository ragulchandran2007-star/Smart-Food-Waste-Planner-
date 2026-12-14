from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.security import create_access_token, get_current_user, require_manager, verify_password
from backend.app.database.init_db import seed_items_and_records
from backend.app.database.session import get_db
from backend.app.ml.feature_cache import invalidate_feature_cache
from backend.app.models.entities import (
    DailyRecord,
    Event,
    FoodItem,
    ManagerOverride,
    Prediction,
    PreparationPlan,
    SimulationResult,
    User,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    username: str = Field(..., examples=["manager"])
    password: str = Field(..., examples=["canteen-manager-demo"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    username: str
    role: str


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username, User.is_active == True).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )
    token = create_access_token(subject=user.username, role=user.role)
    return TokenResponse(access_token=token, username=user.username, role=user.role)


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {"username": user.username, "role": user.role, "is_active": user.is_active}


@router.post("/demo-reset")
def reset_demo_data(
    db: Session = Depends(get_db),
    _manager: User = Depends(require_manager),
):
    """Manager-only one-click reset of demo synthetic + observed records."""
    db.query(ManagerOverride).delete()
    db.query(PreparationPlan).delete()
    db.query(Prediction).delete()
    db.query(SimulationResult).delete()
    db.query(DailyRecord).delete()
    db.query(Event).delete()
    db.query(FoodItem).delete()
    db.commit()
    seed_items_and_records(db)
    invalidate_feature_cache()
    return {"status": "ok", "message": "Demo dataset reset to seeded baseline."}
