from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.analytics.cost_simulator import (
    run_penalty_sensitivity_curve,
    run_three_policy_simulation,
)
from backend.app.core.security import get_current_user, require_manager
from backend.app.database.session import get_db
from backend.app.models.entities import SimulationResult, User
from backend.app.schemas.schemas import SimulationRequest, SimulationResponse

router = APIRouter(prefix="/simulator", tags=["Cost Simulator"])


@router.post("/run", response_model=SimulationResponse)
def run_simulation(
    payload: SimulationRequest,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    return run_three_policy_simulation(
        db=db,
        shortage_penalty_per_unit=payload.shortage_penalty_per_unit,
        waste_disposal_cost_per_unit=payload.waste_disposal_cost_per_unit,
        horizon_days=payload.horizon_days,
        item_id=payload.item_id,
        save_results=payload.save_results,
        organization_id=manager.organization_id,
    )


@router.get("/history")
def list_simulation_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return (
        db.query(SimulationResult)
        .filter(SimulationResult.organization_id == current_user.organization_id)
        .order_by(SimulationResult.created_at.desc())
        .limit(30)
        .all()
    )


@router.get("/sensitivity")
def get_penalty_sensitivity(
    eval_penalty: float = Query(25.0, ge=0, le=500),
    disposal_cost: float = Query(3.0, ge=0, le=100),
    horizon_days: int = Query(30, ge=7, le=90),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return run_penalty_sensitivity_curve(
        db=db,
        waste_disposal_cost_per_unit=disposal_cost,
        eval_penalty_per_unit=eval_penalty,
        horizon_days=horizon_days,
        organization_id=current_user.organization_id,
    )
