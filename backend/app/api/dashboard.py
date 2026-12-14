from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user
from backend.app.database.session import get_db
from backend.app.models.entities import (
    AuditLog,
    CostAssumption,
    DailyRecord,
    Event,
    FoodItem,
    PreparationPlan,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def get_dashboard_summary(
    range_key: str = Query("30d", pattern="^(today|7d|30d|90d|custom)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = current_user.organization_id
    active_items_count = db.query(FoodItem).filter(FoodItem.organization_id == org_id, FoodItem.is_active == True).count()
    total_items_count = db.query(FoodItem).filter(FoodItem.organization_id == org_id).count()

    latest_rec = (
        db.query(DailyRecord)
        .filter(DailyRecord.organization_id == org_id)
        .order_by(DailyRecord.service_date.desc())
        .first()
    )
    if not latest_rec:
        return {
            "has_data": False,
            "date_window": None,
            "kpis": {
                "total_food_items": active_items_count,
                "total_units_prepared": 0,
                "total_units_sold": 0,
                "total_leftover_units": 0,
                "food_waste_cost": 0.0,
                "estimated_lost_sales_cost": 0.0,
                "stock_out_count": 0,
                "reconciliation_mismatch_count": 0,
            },
            "daily_trend": [],
            "popular_items": [],
            "highest_wastage_items": [],
            "stock_out_alerts": [],
            "upcoming_events": [],
            "today_recommendations": [],
            "recent_activities": [],
        }

    ref_end = end_date or latest_rec.service_date
    if range_key == "today":
        ref_start = ref_end
    elif range_key == "7d":
        ref_start = ref_end - timedelta(days=6)
    elif range_key == "30d":
        ref_start = ref_end - timedelta(days=29)
    elif range_key == "90d":
        ref_start = ref_end - timedelta(days=89)
    else:
        ref_start = start_date or (ref_end - timedelta(days=29))

    rows = (
        db.query(DailyRecord, FoodItem)
        .join(FoodItem, DailyRecord.item_id == FoodItem.id)
        .filter(
            DailyRecord.organization_id == org_id,
            DailyRecord.service_date >= ref_start,
            DailyRecord.service_date <= ref_end,
        )
        .order_by(DailyRecord.service_date.asc())
        .all()
    )

    assumption = (
        db.query(CostAssumption)
        .filter(CostAssumption.organization_id == org_id, CostAssumption.is_active == True)
        .first()
    )
    disposal_cost = assumption.waste_disposal_cost_per_unit if assumption else 3.0
    shortage_penalty = assumption.shortage_penalty_per_unit if assumption else 25.0

    total_prepared = 0
    total_sold = 0
    total_leftover = 0
    waste_cost = 0.0
    lost_sales_cost = 0.0
    stock_out_count = 0
    mismatch_count = 0

    by_date = {}
    by_item = {}
    stock_out_alerts = []

    for rec, item in rows:
        total_prepared += rec.units_prepared
        total_sold += rec.units_sold
        total_leftover += rec.leftover_units
        item_waste = rec.leftover_units * (item.preparation_cost + disposal_cost)
        waste_cost += item_waste
        if rec.reconciliation_status != "matched":
            mismatch_count += 1

        # Conservative lost-sales estimate on censored stock-out days: 12% of prepared * (margin + penalty)
        est_unmet = (rec.units_prepared * 0.12) if rec.is_censored else 0.0
        unit_margin = max(1.0, item.selling_price - item.preparation_cost)
        item_lost = est_unmet * (unit_margin + shortage_penalty)
        lost_sales_cost += item_lost

        if rec.is_censored:
            stock_out_count += 1
            stock_out_alerts.append(
                {
                    "service_date": rec.service_date.isoformat(),
                    "item_code": item.item_code,
                    "item_name": item.name,
                    "meal_slot": rec.meal_slot,
                    "units_sold": rec.units_sold,
                    "stock_out_time": rec.stock_out_time or "Before close",
                }
            )

        d_key = rec.service_date.isoformat()
        d_entry = by_date.setdefault(
            d_key,
            {
                "date": d_key,
                "prepared": 0,
                "sold": 0,
                "leftover": 0,
                "waste_cost": 0.0,
            },
        )
        d_entry["prepared"] += rec.units_prepared
        d_entry["sold"] += rec.units_sold
        d_entry["leftover"] += rec.leftover_units
        d_entry["waste_cost"] = round(d_entry["waste_cost"] + item_waste, 2)

        i_entry = by_item.setdefault(
            item.id,
            {
                "item_id": item.id,
                "item_code": item.item_code,
                "item_name": item.name,
                "meal_slot": item.meal_slot,
                "sold": 0,
                "prepared": 0,
                "leftover": 0,
                "waste_cost": 0.0,
                "stock_out_days": 0,
            },
        )
        i_entry["sold"] += rec.units_sold
        i_entry["prepared"] += rec.units_prepared
        i_entry["leftover"] += rec.leftover_units
        i_entry["waste_cost"] = round(i_entry["waste_cost"] + item_waste, 2)
        if rec.is_censored:
            i_entry["stock_out_days"] += 1

    popular_items = sorted(by_item.values(), key=lambda x: x["sold"], reverse=True)[:5]
    highest_wastage = sorted(by_item.values(), key=lambda x: x["waste_cost"], reverse=True)[:5]

    upcoming_events = (
        db.query(Event)
        .filter(Event.organization_id == org_id, Event.event_date >= ref_end, Event.status == "Planned")
        .order_by(Event.event_date.asc())
        .limit(5)
        .all()
    )

    latest_plans = (
        db.query(PreparationPlan, FoodItem)
        .join(FoodItem, PreparationPlan.item_id == FoodItem.id)
        .filter(PreparationPlan.organization_id == org_id)
        .order_by(PreparationPlan.plan_date.desc(), PreparationPlan.id.desc())
        .limit(8)
        .all()
    )

    activities = (
        db.query(AuditLog)
        .filter(AuditLog.organization_id == org_id)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(8)
        .all()
    )

    return {
        "has_data": True,
        "date_window": {"start": ref_start.isoformat(), "end": ref_end.isoformat(), "range_key": range_key},
        "kpis": {
            "total_food_items": total_items_count,
            "active_food_items": active_items_count,
            "total_units_prepared": total_prepared,
            "total_units_sold": total_sold,
            "total_leftover_units": total_leftover,
            "food_waste_cost": round(waste_cost, 2),
            "estimated_lost_sales_cost": round(lost_sales_cost, 2),
            "stock_out_count": stock_out_count,
            "reconciliation_mismatch_count": mismatch_count,
        },
        "daily_trend": list(by_date.values()),
        "popular_items": popular_items,
        "highest_wastage_items": highest_wastage,
        "stock_out_alerts": list(reversed(stock_out_alerts[-10:])),
        "upcoming_events": [
            {
                "id": ev.id,
                "title": ev.title,
                "event_date": ev.event_date.isoformat(),
                "event_type": ev.event_type,
                "status": ev.status,
                "expected_impact_pct": ev.expected_impact_pct,
            }
            for ev in upcoming_events
        ],
        "today_recommendations": [
            {
                "id": p.id,
                "plan_date": p.plan_date.isoformat(),
                "item_name": it.name,
                "meal_slot": p.meal_slot,
                "predicted_demand": p.predicted_demand,
                "recommended_qty": p.recommended_qty,
                "final_qty": p.final_qty,
                "is_overridden": p.is_overridden,
            }
            for p, it in latest_plans
        ],
        "recent_activities": [
            {
                "id": a.id,
                "action": a.action,
                "entity_type": a.entity_type,
                "details": a.details,
                "actor": a.actor,
                "created_at": a.created_at.isoformat(),
            }
            for a in activities
        ],
    }
