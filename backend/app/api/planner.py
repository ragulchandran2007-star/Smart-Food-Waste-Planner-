from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user, require_manager
from backend.app.database.session import get_db
from backend.app.ml.decision_engine import (
    _fallback_empirical_residuals,
    compute_newsvendor_expectations,
    recommend_preparation_quantity,
)
from backend.app.ml.food_safety import apply_food_safety_constraints
from backend.app.ml.forecaster import generate_forecasts_for_date, get_active_bundle
from backend.app.models.entities import (
    CostAssumption,
    FoodItem,
    ManagerOverride,
    Prediction,
    PreparationPlan,
    User,
)
from backend.app.schemas.schemas import (
    CostAssumptionOut,
    CostAssumptionUpdate,
    GeneratePlanRequest,
    ManagerOverrideOut,
    OverrideRequest,
    PreparationPlanOut,
)
from backend.app.services.reconciliation import log_audit

router = APIRouter(prefix="/planner", tags=["Preparation Planner"])


def _get_or_create_cost_assumption(db: Session, organization_id: int) -> CostAssumption:
    obj = (
        db.query(CostAssumption)
        .filter(CostAssumption.organization_id == organization_id, CostAssumption.is_active == True)
        .first()
    )
    if obj:
        return obj
    obj = CostAssumption(
        organization_id=organization_id,
        name="default",
        shortage_penalty_per_unit=25.0,
        waste_disposal_cost_per_unit=3.0,
        conservative_service_level=0.50,
        balanced_service_level=0.72,
        high_demand_service_level=0.90,
        time_horizon_days=30,
        is_active=True,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def _plan_to_out(plan: PreparationPlan, item: FoodItem, pred: Optional[Prediction] = None) -> PreparationPlanOut:
    return PreparationPlanOut(
        id=plan.id,
        plan_date=plan.plan_date,
        meal_slot=plan.meal_slot,
        item_id=plan.item_id,
        item_name=item.name,
        item_code=item.item_code,
        perishability=item.perishability,
        shelf_life_hours=item.shelf_life_hours,
        max_prep_capacity=item.max_prep_capacity,
        policy_name=plan.policy_name,
        shortage_penalty_used=plan.shortage_penalty_used,
        predicted_demand=plan.predicted_demand,
        lower_bound=plan.lower_bound,
        upper_bound=plan.upper_bound,
        recommended_qty=plan.recommended_qty,
        final_qty=plan.final_qty,
        is_overridden=plan.is_overridden,
        is_accepted=bool(plan.is_accepted),
        expected_leftover=plan.expected_leftover,
        expected_shortage=plan.expected_shortage,
        expected_waste_cost=plan.expected_waste_cost,
        expected_lost_sales_cost=plan.expected_lost_sales_cost,
        expected_total_cost=plan.expected_total_cost,
        explanation=plan.explanation,
        censoring_warning=pred.censoring_warning if pred else False,
        censoring_note=pred.censoring_note if pred else None,
        created_at=plan.created_at,
    )


@router.post("/generate", response_model=List[PreparationPlanOut])
def generate_preparation_plan(
    payload: GeneratePlanRequest,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    if (payload.plan_date - date.today()).days > 14:
        raise HTTPException(status_code=400, detail="Plans and forecasts are limited to 14 days ahead.")
    org_id = manager.organization_id
    assumption = _get_or_create_cost_assumption(db, org_id)

    try:
        preds = generate_forecasts_for_date(
            db,
            target_date=payload.plan_date,
            meal_slot=payload.meal_slot,
            organization_id=org_id,
        )
        _, bundle = get_active_bundle(db, organization_id=org_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"{exc} Add at least 21 service days of daily sales records or load the sample dataset first.",
        ) from exc
    item_residuals = bundle.get("item_residuals", {})
    global_residuals = bundle.get("global_residuals", [])
    item_map = {it.id: it for it in db.query(FoodItem).filter(FoodItem.organization_id == org_id).all()}

    # Preserve overridden plans and their override history; only replace non-overridden plans
    q_del = db.query(PreparationPlan).filter(
        PreparationPlan.organization_id == org_id,
        PreparationPlan.plan_date == payload.plan_date,
        PreparationPlan.is_overridden == False,
    )
    if payload.meal_slot:
        q_del = q_del.filter(PreparationPlan.meal_slot == payload.meal_slot)
    q_del.delete(synchronize_session=False)

    q_overridden = db.query(PreparationPlan).filter(
        PreparationPlan.organization_id == org_id,
        PreparationPlan.plan_date == payload.plan_date,
        PreparationPlan.is_overridden == True,
    )
    if payload.meal_slot:
        q_overridden = q_overridden.filter(PreparationPlan.meal_slot == payload.meal_slot)
    overridden_by_item = {p.item_id: p for p in q_overridden.all()}

    plans_out: List[PreparationPlanOut] = []
    for pred in preds:
        item = item_map.get(pred.item_id)
        if not item:
            continue
        if item.id in overridden_by_item:
            plans_out.append(_plan_to_out(overridden_by_item[item.id], item, pred))
            continue
        cal_res = item_residuals.get(item.item_code, global_residuals)
        rec = recommend_preparation_quantity(
            item=item,
            prediction=pred,
            assumption=assumption,
            policy_name=payload.policy_name,
            shortage_penalty_override=payload.shortage_penalty_per_unit,
            calibration_residuals=cal_res,
        )
        plan = PreparationPlan(
            organization_id=org_id,
            plan_date=payload.plan_date,
            meal_slot=item.meal_slot,
            item_id=item.id,
            prediction_id=pred.id,
            policy_name=payload.policy_name,
            shortage_penalty_used=rec["shortage_penalty_used"],
            predicted_demand=pred.predicted_demand,
            lower_bound=pred.lower_bound,
            upper_bound=pred.upper_bound,
            recommended_qty=rec["recommended_qty"],
            final_qty=rec["recommended_qty"],
            is_overridden=False,
            expected_leftover=rec["expected_leftover"],
            expected_shortage=rec["expected_shortage"],
            expected_waste_cost=rec["expected_waste_cost"],
            expected_lost_sales_cost=rec["expected_lost_sales_cost"],
            expected_total_cost=rec["expected_total_cost"],
            explanation=rec["explanation"],
        )
        db.add(plan)
        db.flush()
        plans_out.append(_plan_to_out(plan, item, pred))

    log_audit(
        db,
        "GENERATE_PREP_PLAN",
        "PreparationPlan",
        payload.plan_date.isoformat(),
        f"Generated {len(plans_out)} preparation recommendations for {payload.plan_date} ({payload.policy_name} policy, penalty=Rs.{payload.shortage_penalty_per_unit or assumption.shortage_penalty_per_unit}).",
        actor=manager.username,
        organization_id=org_id,
    )
    db.commit()
    return plans_out


@router.get("/plans", response_model=List[PreparationPlanOut])
def list_preparation_plans(
    plan_date: Optional[date] = None,
    meal_slot: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = (
        db.query(PreparationPlan, FoodItem)
        .join(FoodItem, PreparationPlan.item_id == FoodItem.id)
        .filter(PreparationPlan.organization_id == current_user.organization_id)
    )
    if plan_date:
        q = q.filter(PreparationPlan.plan_date == plan_date)
    if meal_slot:
        q = q.filter(PreparationPlan.meal_slot == meal_slot)
    rows = q.order_by(PreparationPlan.plan_date.desc(), PreparationPlan.item_id.asc()).limit(100).all()

    pred_ids = [p.prediction_id for p, _ in rows if p.prediction_id is not None]
    pred_map = {pr.id: pr for pr in db.query(Prediction).filter(Prediction.id.in_(pred_ids)).all()} if pred_ids else {}
    return [_plan_to_out(p, it, pred_map.get(p.prediction_id)) for p, it in rows]


@router.post("/plans/{plan_id}/override", response_model=PreparationPlanOut)
def override_preparation_plan(
    plan_id: int,
    payload: OverrideRequest,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    plan = db.query(PreparationPlan).filter(PreparationPlan.id == plan_id, PreparationPlan.organization_id == org_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Preparation plan not found.")
    item = db.query(FoodItem).filter(FoodItem.id == plan.item_id, FoodItem.organization_id == org_id).first()
    assumption = db.query(CostAssumption).filter(CostAssumption.organization_id == org_id, CostAssumption.is_active == True).first()

    if payload.final_qty < item.min_prep_qty or payload.final_qty > item.max_prep_capacity:
        raise HTTPException(
            status_code=400,
            detail=f"Override quantity must be within item bounds [{item.min_prep_qty}, {item.max_prep_capacity}].",
        )

    safety = apply_food_safety_constraints(
        raw_qty=payload.final_qty,
        min_prep_qty=item.min_prep_qty,
        max_prep_capacity=item.max_prep_capacity,
        perishability=item.perishability,
        shelf_life_hours=item.shelf_life_hours,
        upper_bound=plan.upper_bound,
    )
    if payload.final_qty > safety.constrained_qty:
        raise HTTPException(
            status_code=400,
            detail=f"Override exceeds shelf-life safety cap ({safety.constrained_qty} units max: {safety.constraint_applied}).",
        )

    actor_name = manager.full_name or manager.username
    override_rec = ManagerOverride(
        organization_id=org_id,
        preparation_plan_id=plan.id,
        item_id=item.id,
        plan_date=plan.plan_date,
        original_recommended_qty=plan.recommended_qty,
        final_qty=payload.final_qty,
        reason=payload.reason,
        manager_name=actor_name,
    )
    db.add(override_rec)

    _, bundle = get_active_bundle(db, organization_id=org_id)
    residuals = bundle.get("item_residuals", {}).get(item.item_code, bundle.get("global_residuals", []))
    if not residuals or len(residuals) < 5:
        residuals = _fallback_empirical_residuals(plan.predicted_demand, plan.lower_bound, plan.upper_bound)
    exp = compute_newsvendor_expectations(
        qty=payload.final_qty,
        mu=plan.predicted_demand,
        residuals=residuals,
        unit_prep_cost=item.preparation_cost,
        unit_margin=max(1.0, item.selling_price - item.preparation_cost),
        shortage_penalty_per_unit=plan.shortage_penalty_used,
        waste_disposal_cost=assumption.waste_disposal_cost_per_unit if assumption else 3.0,
    )

    plan.final_qty = payload.final_qty
    plan.is_overridden = True
    plan.is_accepted = True
    plan.expected_leftover = exp["expected_leftover"]
    plan.expected_shortage = exp["expected_shortage"]
    plan.expected_waste_cost = exp["expected_waste_cost"]
    plan.expected_lost_sales_cost = exp["expected_lost_sales_cost"]
    plan.expected_total_cost = exp["expected_total_cost"]

    log_audit(
        db,
        "MANAGER_OVERRIDE",
        "PreparationPlan",
        plan.id,
        f"Overrode {item.name} on {plan.plan_date}: {plan.recommended_qty} -> {payload.final_qty}. Reason: {payload.reason}",
        actor=manager.username,
        organization_id=org_id,
    )
    db.commit()
    db.refresh(plan)
    pred = db.query(Prediction).filter(Prediction.id == plan.prediction_id).first() if plan.prediction_id else None
    return _plan_to_out(plan, item, pred)


@router.post("/plans/{plan_id}/accept", response_model=PreparationPlanOut)
def accept_preparation_plan(
    plan_id: int,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    plan = db.query(PreparationPlan).filter(PreparationPlan.id == plan_id, PreparationPlan.organization_id == org_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Preparation plan not found.")
    item = db.query(FoodItem).filter(FoodItem.id == plan.item_id, FoodItem.organization_id == org_id).first()
    plan.is_accepted = True
    log_audit(
        db,
        "ACCEPT_PLAN",
        "PreparationPlan",
        plan.id,
        f"Accepted {plan.final_qty} units for {item.name if item else plan.item_id} on {plan.plan_date}.",
        actor=manager.username,
        organization_id=org_id,
    )
    db.commit()
    db.refresh(plan)
    pred = db.query(Prediction).filter(Prediction.id == plan.prediction_id).first() if plan.prediction_id else None
    return _plan_to_out(plan, item, pred)


@router.get("/overrides", response_model=List[ManagerOverrideOut])
def list_manager_overrides(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = (
        db.query(ManagerOverride, FoodItem)
        .join(FoodItem, ManagerOverride.item_id == FoodItem.id)
        .filter(ManagerOverride.organization_id == current_user.organization_id)
        .order_by(ManagerOverride.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        ManagerOverrideOut(
            id=o.id,
            preparation_plan_id=o.preparation_plan_id,
            item_id=o.item_id,
            item_name=it.name,
            plan_date=o.plan_date,
            original_recommended_qty=o.original_recommended_qty,
            final_qty=o.final_qty,
            reason=o.reason,
            manager_name=o.manager_name,
            created_at=o.created_at,
        )
        for o, it in rows
    ]


@router.get("/assumptions", response_model=CostAssumptionOut)
def get_cost_assumptions(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return _get_or_create_cost_assumption(db, current_user.organization_id)


@router.put("/assumptions", response_model=CostAssumptionOut)
def update_cost_assumptions(
    payload: CostAssumptionUpdate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    obj = _get_or_create_cost_assumption(db, org_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    log_audit(db, "UPDATE_COST_ASSUMPTIONS", "CostAssumption", obj.id, f"Updated cost assumptions: penalty=Rs.{obj.shortage_penalty_per_unit}.", actor=manager.username, organization_id=org_id)
    db.commit()
    db.refresh(obj)
    return obj
