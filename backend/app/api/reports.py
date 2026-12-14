import csv
import io
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.analytics.eda_service import compute_eda_report, generate_eda_figures
from backend.app.core.security import get_current_user, require_manager
from backend.app.database.session import get_db
from backend.app.models.entities import (
    CostAssumption,
    DailyRecord,
    FoodItem,
    ManagerOverride,
    ModelMetric,
    ModelVersion,
    PreparationPlan,
    SimulationResult,
    User,
)
from backend.app.services.csv_service import generate_pdf_report_bytes, sanitize_csv_cell

router = APIRouter(prefix="/reports", tags=["Analytics & Reports"])


@router.get("/eda")
def get_eda_and_data_quality(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return compute_eda_report(db, organization_id=current_user.organization_id)


@router.post("/eda/figures")
def create_eda_figures(
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    paths = generate_eda_figures(db, organization_id=manager.organization_id)
    return {"generated": len(paths), "files": paths}


@router.get("/generate")
def generate_report_data(
    report_type: str = Query(
        "wastage",
        pattern="^(daily_sales|weekly_sales|monthly_sales|item_demand|wastage|lost_sales|forecast_accuracy|model_comparison|preparation_recommendations|manager_overrides|cost_simulation|data_quality)$",
    ),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    item_id: Optional[int] = None,
    meal_slot: Optional[str] = None,
    export_format: str = Query("json", pattern="^(json|csv|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    title, subtitle, headers, rows = _build_report_table(
        db, report_type, start_date, end_date, item_id, meal_slot, current_user.organization_id
    )

    if export_format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([sanitize_csv_cell(h) for h in headers])
        writer.writerows([[sanitize_csv_cell(c) for c in r] for r in rows])
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=canteen_{report_type}_report.csv"},
        )

    if export_format == "pdf":
        pdf_bytes = generate_pdf_report_bytes(title, subtitle, headers, [[str(c) for c in r] for r in rows])
        return StreamingResponse(
            iter([pdf_bytes]),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=canteen_{report_type}_report.pdf"},
        )

    return {
        "report_type": report_type,
        "title": title,
        "subtitle": subtitle,
        "headers": headers,
        "rows": rows,
        "row_count": len(rows),
    }


def _build_report_table(
    db: Session,
    report_type: str,
    start_date: Optional[date],
    end_date: Optional[date],
    item_id: Optional[int],
    meal_slot: Optional[str],
    organization_id: int = 1,
):
    assumption = (
        db.query(CostAssumption)
        .filter(CostAssumption.is_active == True, CostAssumption.organization_id == organization_id)
        .first()
    )
    disposal_cost = assumption.waste_disposal_cost_per_unit if assumption else 3.0
    shortage_penalty = assumption.shortage_penalty_per_unit if assumption else 25.0

    def filtered_records():
        q = (
            db.query(DailyRecord, FoodItem)
            .join(FoodItem, DailyRecord.item_id == FoodItem.id)
            .filter(DailyRecord.organization_id == organization_id, FoodItem.organization_id == organization_id)
        )
        if start_date:
            q = q.filter(DailyRecord.service_date >= start_date)
        if end_date:
            q = q.filter(DailyRecord.service_date <= end_date)
        if item_id:
            q = q.filter(DailyRecord.item_id == item_id)
        if meal_slot:
            q = q.filter(DailyRecord.meal_slot == meal_slot)
        return q.order_by(DailyRecord.service_date.desc(), DailyRecord.item_id.asc()).all()

    if report_type in ("daily_sales", "weekly_sales", "monthly_sales"):
        recs = filtered_records()
        buckets = {}
        for rec, item in recs:
            if report_type == "daily_sales":
                key = rec.service_date.isoformat()
            elif report_type == "weekly_sales":
                iso = rec.service_date.isocalendar()
                key = f"{iso.year}-W{iso.week:02d}"
            else:
                key = rec.service_date.strftime("%Y-%m")
            b = buckets.setdefault(key, [key, 0, 0, 0, 0.0])
            b[1] += rec.units_prepared
            b[2] += rec.units_sold
            b[3] += rec.leftover_units
            b[4] = round(b[4] + rec.units_sold * item.selling_price, 2)
        headers = ["Period", "Units Prepared", "Units Sold", "Leftover Units", "Gross Revenue (Rs.)"]
        rows = list(buckets.values())
        return f"{report_type.replace('_', ' ').title()} Report", "Aggregated from verified daily_records.", headers, rows

    if report_type == "item_demand":
        recs = filtered_records()
        by_it = {}
        for rec, item in recs:
            b = by_it.setdefault(item.item_code, [item.item_code, item.name, item.meal_slot, 0, 0, 0])
            b[3] += rec.units_prepared
            b[4] += rec.units_sold
            b[5] += (1 if rec.is_censored else 0)
        headers = ["Item Code", "Item Name", "Meal Slot", "Total Prepared", "Total Sold", "Stock-Out Days"]
        return "Item-Wise Demand Report", "Item demand and censoring summary.", headers, list(by_it.values())

    if report_type == "wastage":
        recs = filtered_records()
        by_it = {}
        for rec, item in recs:
            w_cost = rec.leftover_units * (item.preparation_cost + disposal_cost)
            b = by_it.setdefault(item.item_code, [item.item_code, item.name, 0, 0.0])
            b[2] += rec.leftover_units
            b[3] = round(b[3] + w_cost, 2)
        headers = ["Item Code", "Item Name", "Total Leftover Units", "Estimated Waste Cost (Rs.)"]
        return "Food Wastage Report", f"Includes prep cost + Rs.{disposal_cost}/unit disposal.", headers, list(by_it.values())

    if report_type == "lost_sales":
        recs = [r for r in filtered_records() if r[0].is_censored]
        headers = ["Date", "Item", "Meal Slot", "Units Sold (Censored)", "Stock-Out Time", "Est. Lost-Sales Cost (Rs.)"]
        rows = []
        for rec, item in recs:
            est_unmet = round(rec.units_prepared * 0.12, 1)
            cost = round(est_unmet * (max(1.0, item.selling_price - item.preparation_cost) + shortage_penalty), 2)
            rows.append([rec.service_date.isoformat(), item.name, rec.meal_slot, rec.units_sold, rec.stock_out_time or "-", cost])
        return "Lost-Sales & Stock-Out Report", f"Assumes shortage penalty Rs.{shortage_penalty}/unit + margin.", headers, rows

    if report_type in ("forecast_accuracy", "model_comparison"):
        mv = (
            db.query(ModelVersion)
            .filter(ModelVersion.is_active == True, ModelVersion.organization_id == organization_id)
            .first()
        )
        if not mv:
            return "Model Comparison Report", "No trained model yet.", ["Status"], [["No model trained"]]
        metrics = db.query(ModelMetric).filter(ModelMetric.model_version_id == mv.id).all()
        headers = ["Candidate", "Split", "MAE", "RMSE", "WAPE (%)", "Bias", "Selected"]
        rows = [[m.candidate_name, m.split_name, m.mae, m.rmse, m.wape, m.bias, "Yes" if m.is_selected else "No"] for m in metrics]
        return "Forecast Accuracy & Model Comparison Report", f"Active Model: {mv.model_name} ({mv.version_tag})", headers, rows

    if report_type == "preparation_recommendations":
        plans = (
            db.query(PreparationPlan, FoodItem)
            .join(FoodItem, PreparationPlan.item_id == FoodItem.id)
            .filter(PreparationPlan.organization_id == organization_id, FoodItem.organization_id == organization_id)
            .order_by(PreparationPlan.plan_date.desc())
            .limit(100)
            .all()
        )
        headers = ["Date", "Item", "Policy", "Forecast", "Recommended", "Final Qty", "Overridden", "Exp. Total Cost (Rs.)"]
        rows = [[p.plan_date.isoformat(), it.name, p.policy_name, p.predicted_demand, p.recommended_qty, p.final_qty, "Yes" if p.is_overridden else "No", p.expected_total_cost] for p, it in plans]
        return "Preparation Recommendations Report", "System recommendations vs manager final quantities.", headers, rows

    if report_type == "manager_overrides":
        ovs = (
            db.query(ManagerOverride, FoodItem)
            .join(FoodItem, ManagerOverride.item_id == FoodItem.id)
            .filter(ManagerOverride.organization_id == organization_id, FoodItem.organization_id == organization_id)
            .order_by(ManagerOverride.created_at.desc())
            .all()
        )
        headers = ["Plan Date", "Item", "Original Rec.", "Final Qty", "Reason", "Manager", "Timestamp"]
        rows = [[o.plan_date.isoformat(), it.name, o.original_recommended_qty, o.final_qty, o.reason, o.manager_name, o.created_at.isoformat()] for o, it in ovs]
        return "Manager Override History", "Full audit trail of human-in-the-loop overrides.", headers, rows

    if report_type == "cost_simulation":
        sims = (
            db.query(SimulationResult)
            .filter(SimulationResult.organization_id == organization_id)
            .order_by(SimulationResult.created_at.desc())
            .limit(30)
            .all()
        )
        headers = ["Run Label", "Policy", "Shortage Penalty", "Prepared", "Leftover", "Stock-Outs", "Waste Cost", "Lost-Sales Cost", "Total Cost"]
        rows = [[s.run_label, s.policy_name, s.shortage_penalty_per_unit, s.total_prepared, s.total_leftover, s.stock_out_events, s.estimated_waste_cost, s.estimated_lost_sales_cost, s.total_expected_cost] for s in sims]
        return "Cost Simulation Report", "Three-policy cost trade-off history.", headers, rows

    # data_quality
    eda = compute_eda_report(db, organization_id=organization_id)
    headers = ["Metric", "Value"]
    rows = [
        ["Total Records", eda["total_records"]],
        ["Unique Days", eda["unique_days"]],
        ["Duplicate Keys", eda["duplicate_count"]],
        ["Reconciliation Matched", eda["reconciliation_summary"]["matched"]],
        ["Reconciliation Mismatch", eda["reconciliation_summary"]["mismatch"]],
        ["Censored Stock-Out Rows", eda["censoring_summary"]["censored_count"]],
        ["Censored Rate (%)", eda["censoring_summary"]["censored_pct"]],
    ]
    return "Data Quality & Reconciliation Report", "Inventory reconciliation and stock-out audit metrics.", headers, rows
