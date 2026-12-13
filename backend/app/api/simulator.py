from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.analytics.cost_simulator import run_three_policy_simulation
from backend.app.database.session import get_db
from backend.app.models.entities import SimulationResult
from backend.app.schemas.schemas import SimulationRequest, SimulationResponse

router = APIRouter(prefix="/simulator", tags=["Cost Simulator"])


@router.post("/run", response_model=SimulationResponse)
def run_simulation(payload: SimulationRequest, db: Session = Depends(get_db)):
    return run_three_policy_simulation(
        db=db,
        shortage_penalty_per_unit=payload.shortage_penalty_per_unit,
        waste_disposal_cost_per_unit=payload.waste_disposal_cost_per_unit,
        horizon_days=payload.horizon_days,
        item_id=payload.item_id,
        save_results=payload.save_results,
    )


@router.get("/history")
def list_simulation_history(db: Session = Depends(get_db)):
    return db.query(SimulationResult).order_by(SimulationResult.created_at.desc()).limit(30).all()
