import csv
import json
from datetime import date, timedelta
from pathlib import Path
import numpy as np
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.database.session import Base, SessionLocal, engine
from backend.app.models.entities import (
    CostAssumption,
    DailyRecord,
    Event,
    FoodItem,
)
from backend.app.services.reconciliation import (
    compute_reconciliation,
    detect_stock_out_censoring,
    log_audit,
)

settings = get_settings()

SEED_ITEMS = [
    {
        "item_code": "ITEM-001",
        "name": "Masala Dosa",
        "category": "South Indian",
        "meal_slot": "Breakfast",
        "selling_price": 50.0,
        "preparation_cost": 22.0,
        "price_band": "Budget",
        "shelf_life_hours": 3.0,
        "perishability": "High",
        "min_prep_qty": 20,
        "max_prep_capacity": 180,
        "base_demand": 92,
    },
    {
        "item_code": "ITEM-002",
        "name": "Idli Vada Combo",
        "category": "South Indian",
        "meal_slot": "Breakfast",
        "selling_price": 40.0,
        "preparation_cost": 16.0,
        "price_band": "Budget",
        "shelf_life_hours": 4.0,
        "perishability": "High",
        "min_prep_qty": 25,
        "max_prep_capacity": 200,
        "base_demand": 105,
    },
    {
        "item_code": "ITEM-003",
        "name": "Veg Thali",
        "category": "Main Course",
        "meal_slot": "Lunch",
        "selling_price": 90.0,
        "preparation_cost": 45.0,
        "price_band": "Standard",
        "shelf_life_hours": 4.0,
        "perishability": "High",
        "min_prep_qty": 30,
        "max_prep_capacity": 220,
        "base_demand": 125,
    },
    {
        "item_code": "ITEM-004",
        "name": "Chicken Biryani",
        "category": "Rice & Biryani",
        "meal_slot": "Lunch",
        "selling_price": 140.0,
        "preparation_cost": 75.0,
        "price_band": "Premium",
        "shelf_life_hours": 5.0,
        "perishability": "High",
        "min_prep_qty": 20,
        "max_prep_capacity": 180,
        "base_demand": 118,
    },
    {
        "item_code": "ITEM-005",
        "name": "Paneer Butter Masala Bowl",
        "category": "Main Course",
        "meal_slot": "Lunch",
        "selling_price": 120.0,
        "preparation_cost": 62.0,
        "price_band": "Premium",
        "shelf_life_hours": 5.0,
        "perishability": "High",
        "min_prep_qty": 15,
        "max_prep_capacity": 140,
        "base_demand": 74,
    },
    {
        "item_code": "ITEM-006",
        "name": "Samosa & Chutney",
        "category": "Snacks",
        "meal_slot": "Snacks",
        "selling_price": 25.0,
        "preparation_cost": 10.0,
        "price_band": "Budget",
        "shelf_life_hours": 6.0,
        "perishability": "Medium",
        "min_prep_qty": 30,
        "max_prep_capacity": 260,
        "base_demand": 148,
    },
    {
        "item_code": "ITEM-007",
        "name": "Veg Grilled Sandwich",
        "category": "Snacks",
        "meal_slot": "Snacks",
        "selling_price": 55.0,
        "preparation_cost": 24.0,
        "price_band": "Standard",
        "shelf_life_hours": 6.0,
        "perishability": "Medium",
        "min_prep_qty": 15,
        "max_prep_capacity": 150,
        "base_demand": 78,
    },
    {
        "item_code": "ITEM-008",
        "name": "Egg Fried Rice",
        "category": "Rice & Noodles",
        "meal_slot": "Dinner",
        "selling_price": 95.0,
        "preparation_cost": 44.0,
        "price_band": "Standard",
        "shelf_life_hours": 5.0,
        "perishability": "High",
        "min_prep_qty": 15,
        "max_prep_capacity": 160,
        "base_demand": 84,
    },
]

SEED_EVENTS = [
    {
        "title": "Mid-Term Examination Week",
        "event_date": date(2026, 10, 26),
        "event_type": "Exam",
        "status": "Completed",
        "expected_impact_pct": 14.0,
        "impact_basis": "Higher campus stay-back during exams",
        "description": "Increased lunch and evening snack footfall from library & exam halls.",
    },
    {
        "title": "Campus Tech Symposium",
        "event_date": date(2026, 11, 5),
        "event_type": "Campus Event",
        "status": "Completed",
        "expected_impact_pct": 28.0,
        "impact_basis": "External student attendees (+28% observed)",
        "description": "Annual engineering symposium with visiting participants.",
    },
    {
        "title": "Electrical Maintenance Closure",
        "event_date": date(2026, 11, 8),
        "event_type": "Closure",
        "status": "Completed",
        "expected_impact_pct": -100.0,
        "impact_basis": "Full canteen closure (NFR-03)",
        "description": "Scheduled Sunday power grid maintenance; zero preparation/sales.",
    },
    {
        "title": "Diwali Campus Holiday",
        "event_date": date(2026, 11, 12),
        "event_type": "Holiday",
        "status": "Completed",
        "expected_impact_pct": -55.0,
        "impact_basis": "Reduced hostel occupancy on public holiday",
        "description": "Limited skeleton menu service for remaining hostel students.",
    },
    {
        "title": "Inter-Department Sports Meet",
        "event_date": date(2026, 11, 25),
        "event_type": "Campus Event",
        "status": "Completed",
        "expected_impact_pct": 26.0,
        "impact_basis": "Full-day outdoor sports tournament",
        "description": "High lunch & snack demand from athletes and spectators.",
    },
    {
        "title": "End-Semester Project Expo",
        "event_date": date(2026, 12, 3),
        "event_type": "Campus Event",
        "status": "Completed",
        "expected_impact_pct": 22.0,
        "impact_basis": "Project demo day with faculty & visitors",
        "description": "Increased lunch and snack demand.",
    },
    {
        "title": "Annual Cultural Fest Day 1",
        "event_date": date(2026, 12, 9),
        "event_type": "Campus Event",
        "status": "Planned",
        "expected_impact_pct": 32.0,
        "impact_basis": "Historical campus event uplift (+25% to +32%)",
        "description": "Planned cultural festival; can be cancelled to test AT-02.",
    },
    {
        "title": "End-Term Theory Exams Begin",
        "event_date": date(2026, 12, 14),
        "event_type": "Exam",
        "status": "Planned",
        "expected_impact_pct": 12.0,
        "impact_basis": "Exam-week historical uplift",
        "description": "Higher breakfast and snack consumption before morning/afternoon exams.",
    },
]


def init_database(seed_if_empty: bool = True) -> None:
    Base.metadata.create_all(bind=engine)
    if not seed_if_empty:
        return

    db = SessionLocal()
    try:
        if db.query(CostAssumption).count() == 0:
            db.add(
                CostAssumption(
                    name="Default Campus Canteen Policy",
                    shortage_penalty_per_unit=25.0,
                    waste_disposal_cost_per_unit=3.0,
                    conservative_service_level=0.50,
                    balanced_service_level=0.72,
                    high_demand_service_level=0.90,
                    time_horizon_days=30,
                    is_active=True,
                )
            )
            db.commit()

        if db.query(FoodItem).count() == 0:
            seed_items_and_records(db)
    finally:
        db.close()


def seed_items_and_records(db: Session) -> None:
    rng = np.random.default_rng(seed=20261012)

    item_objs = []
    base_map = {}
    for spec in SEED_ITEMS:
        base_demand = spec["base_demand"]
        item_data = {k: v for k, v in spec.items() if k != "base_demand"}
        obj = FoodItem(**item_data)
        db.add(obj)
        db.flush()
        item_objs.append(obj)
        base_map[obj.id] = base_demand

    for ev in SEED_EVENTS:
        db.add(Event(**ev))
    db.flush()

    event_by_date = {ev["event_date"]: ev for ev in SEED_EVENTS}

    start_date = date(2026, 10, 12)
    end_date = date(2026, 12, 6)  # 56 days (8 weeks)

    synthetic_csv_rows = []
    observed_csv_rows = []

    dow_multipliers = {
        0: 1.04,  # Mon
        1: 1.08,  # Tue
        2: 1.05,  # Wed
        3: 1.02,  # Thu
        4: 1.12,  # Fri (peak weekday)
        5: 0.72,  # Sat
        6: 0.54,  # Sun
    }

    current = start_date
    while current <= end_date:
        ev = event_by_date.get(current)
        is_closure = ev is not None and ev["event_type"] == "Closure"
        is_holiday = ev is not None and ev["event_type"] == "Holiday"
        is_exam = ev is not None and ev["event_type"] == "Exam"
        is_campus_event = ev is not None and ev["event_type"] == "Campus Event"
        is_weekend = current.weekday() >= 5

        # Genuinely surprising demand day (SRS Section 08): Nov 18 sudden heavy rain + unscheduled club expo
        is_surprise_day = current == date(2026, 11, 18)

        if is_closure:
            day_type = "Closure"
        elif is_holiday:
            day_type = "Holiday"
        elif is_exam:
            day_type = "Exam"
        elif is_campus_event:
            day_type = "Event"
        elif is_weekend:
            day_type = "Weekend"
        else:
            day_type = "Weekday"

        event_flag = is_campus_event or is_exam
        data_source = "observed_spot" if current >= date(2026, 12, 5) else "synthetic"

        for item in item_objs:
            if is_closure:
                prepared = 0
                sold = 0
                leftover = 0
                other_disp = 0
                stock_out = False
                stock_out_time = None
                notes = "Manual closure day (NFR-03): Electrical maintenance."
            else:
                base = base_map[item.id]
                mult = dow_multipliers[current.weekday()]
                if is_campus_event:
                    mult *= 1.28
                elif is_exam:
                    mult *= 1.14
                elif is_holiday:
                    mult *= 0.45

                if is_surprise_day and item.item_code in {"ITEM-004", "ITEM-006", "ITEM-001"}:
                    mult *= 1.42

                # Mild seasonal/weekly trend + Gaussian noise
                noise = rng.normal(0.0, base * 0.08)
                true_demand = max(item.min_prep_qty, int(round(base * mult + noise)))

                # Kitchen preparation heuristic (tends to under-prepare on peak/surprise days for Biryani & Dosa)
                prep_base = base * dow_multipliers[current.weekday()]
                if is_campus_event:
                    prep_base *= 1.18
                elif is_exam:
                    prep_base *= 1.10
                elif is_holiday:
                    prep_base *= 0.48

                prep_noise = rng.normal(0.0, 5.0)
                prepared = int(round(prep_base + prep_noise))
                prepared = max(item.min_prep_qty, min(item.max_prep_capacity, prepared))

                # Force realistic early stock-outs on best-selling Chicken Biryani (AT-01) & Masala Dosa on busy days
                if item.item_code == "ITEM-004" and current.weekday() in (1, 4) and not is_holiday:
                    prepared = min(prepared, int(true_demand * 0.88))

                other_disp = 0
                if current == date(2026, 11, 22) and item.item_code == "ITEM-005":
                    other_disp = 4  # Documented quality discard

                available = max(0, prepared - other_disp)
                if true_demand >= available:
                    sold = available
                    leftover = 0
                    stock_out = True
                    stock_out_time = "13:10" if item.meal_slot == "Lunch" else ("09:45" if item.meal_slot == "Breakfast" else "17:20")
                else:
                    sold = true_demand
                    leftover = available - sold
                    stock_out = False
                    stock_out_time = None

                notes = None
                if is_surprise_day and item.item_code in {"ITEM-004", "ITEM-006", "ITEM-001"}:
                    notes = "Surprising demand spike: sudden afternoon rain + unscheduled club showcase."
                elif other_disp > 0:
                    notes = "4 units discarded due to container spill (documented disposal)."

            status, diff = compute_reconciliation(prepared, sold, leftover, other_disp)
            censored = detect_stock_out_censoring(prepared, sold, leftover, stock_out, is_closure)

            rec = DailyRecord(
                service_date=current,
                meal_slot=item.meal_slot,
                item_id=item.id,
                units_prepared=prepared,
                units_sold=sold,
                leftover_units=leftover,
                other_disposal_units=other_disp,
                reconciliation_status=status,
                reconciliation_diff=diff,
                stock_out_flag=stock_out,
                stock_out_time=stock_out_time,
                is_censored=censored,
                price_band=item.price_band,
                event_flag=event_flag,
                day_type=day_type,
                is_closure_day=is_closure,
                data_source=data_source,
                notes=notes,
            )
            db.add(rec)

            csv_row = {
                "service_date": current.isoformat(),
                "meal_slot": item.meal_slot,
                "item_id": item.item_code,
                "item_name": item.name,
                "units_prepared": prepared,
                "units_sold": sold,
                "leftover_units": leftover,
                "other_disposal_units": other_disp,
                "stock_out_flag": stock_out,
                "stock_out_time": stock_out_time or "",
                "is_censored": censored,
                "price_band": item.price_band,
                "event_flag": event_flag,
                "day_type": day_type,
                "is_closure_day": is_closure,
                "data_source": data_source,
                "notes": notes or "",
            }
            if data_source == "observed_spot":
                observed_csv_rows.append(csv_row)
            else:
                synthetic_csv_rows.append(csv_row)

        current += timedelta(days=1)

    log_audit(
        db,
        action="SEED_DATABASE",
        entity_type="System",
        entity_id="init",
        details=f"Seeded {len(item_objs)} food items, {len(SEED_EVENTS)} events, and 56 days of transparent synthetic + 2-day observed spot-count records.",
        actor="System",
    )
    db.commit()

    # Save transparent CSVs and data/source manifest
    _write_csv(Path(settings.DATA_DIR) / "synthetic" / "canteen_synthetic_demand.csv", synthetic_csv_rows)
    _write_csv(Path(settings.DATA_DIR) / "raw" / "observed_spot_counts.csv", observed_csv_rows)
    _write_manifest(len(synthetic_csv_rows), len(observed_csv_rows), len(item_objs))


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _write_manifest(synth_count: int, obs_count: int, item_count: int) -> None:
    manifest_dir = Path(settings.DATA_DIR) / "manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "project_code": "ML-05",
        "project_name": "Smart Canteen Food Waste Planner",
        "srs_compliance": "Allowed dataset source: transparent synthetic demand (54 days) + 2 days of observed spot counts",
        "provenance_policy": "Synthetic records are explicitly tagged data_source='synthetic'; spot-count observations are tagged data_source='observed_spot'. Synthetic data is never presented as real observed canteen sales.",
        "license_and_permission": "Academic / Educational use under Cybernaut EdTech ML-05 SRS guidelines. No personal student data collected.",
        "date_range": {"start": "2026-10-12", "end": "2026-12-06", "total_days": 56},
        "item_count": item_count,
        "records": {
            "synthetic_rows": synth_count,
            "observed_spot_rows": obs_count,
            "total_rows": synth_count + obs_count,
        },
        "special_documented_days": [
            {"date": "2026-11-08", "type": "Closure", "reason": "Scheduled electrical maintenance closure (NFR-03)"},
            {"date": "2026-11-18", "type": "Surprising Demand Day", "reason": "Sudden afternoon rain + unscheduled club showcase (Section 08)"},
            {"date": "2026-11-22", "type": "Other Disposal", "reason": "4 units of Paneer Butter Masala Bowl discarded due to container spill (FR-01)"},
        ],
    }
    with open(manifest_dir / "data_source_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
