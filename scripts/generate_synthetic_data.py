"""
Documented, Seeded Synthetic Demand Generator (Cybernaut ML-05, Phase 1.1)

Generates 54 days of transparent synthetic demand (2026-10-12 to 2026-12-04) with a
realistic ~14-18% overall stock-out censoring rate (higher on best-selling Chicken Biryani
and Masala Dosa) and writes hidden ground-truth demand to:
  data/synthetic/_ground_truth_demand.csv
This ground-truth file is used ONLY to validate censoring imputation strategies and is
NEVER used as a model feature.

Note: Raw observed spot-count files in data/raw/ are never overwritten once created.
"""
import csv
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Tuple
import numpy as np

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
        "affected_meal_slots": "Lunch,Snacks",
        "description": "Increased lunch and evening snack footfall from library & exam halls.",
    },
    {
        "title": "Campus Tech Symposium",
        "event_date": date(2026, 11, 5),
        "event_type": "Campus Event",
        "status": "Completed",
        "expected_impact_pct": 28.0,
        "impact_basis": "External student attendees (+28% observed)",
        "affected_meal_slots": "Lunch,Snacks",
        "description": "Annual engineering symposium with visiting participants.",
    },
    {
        "title": "Electrical Maintenance Closure",
        "event_date": date(2026, 11, 8),
        "event_type": "Closure",
        "status": "Completed",
        "expected_impact_pct": -100.0,
        "impact_basis": "Full canteen closure (NFR-03)",
        "affected_meal_slots": "All",
        "description": "Scheduled Sunday power grid maintenance; zero preparation/sales.",
    },
    {
        "title": "Diwali Campus Holiday",
        "event_date": date(2026, 11, 12),
        "event_type": "Holiday",
        "status": "Completed",
        "expected_impact_pct": -55.0,
        "impact_basis": "Reduced hostel occupancy on public holiday",
        "affected_meal_slots": "All",
        "description": "Limited skeleton menu service for remaining hostel students.",
    },
    {
        "title": "Inter-Department Sports Meet",
        "event_date": date(2026, 11, 25),
        "event_type": "Campus Event",
        "status": "Completed",
        "expected_impact_pct": 26.0,
        "impact_basis": "Full-day outdoor sports tournament",
        "affected_meal_slots": "Lunch,Snacks",
        "description": "High lunch & snack demand from athletes and spectators.",
    },
    {
        "title": "End-Semester Project Expo",
        "event_date": date(2026, 12, 3),
        "event_type": "Campus Event",
        "status": "Completed",
        "expected_impact_pct": 24.0,
        "impact_basis": "Project demo day with faculty & visitors",
        "affected_meal_slots": "Lunch,Snacks",
        "description": "Increased lunch and snack demand.",
    },
    {
        "title": "Annual Cultural Fest Day 1",
        "event_date": date(2026, 12, 9),
        "event_type": "Campus Event",
        "status": "Planned",
        "expected_impact_pct": 30.0,
        "impact_basis": "Historical campus event uplift (+26% to +30% on Lunch & Snacks)",
        "affected_meal_slots": "Lunch,Snacks",
        "description": "Planned cultural festival affecting Lunch & Snacks; Breakfast unaffected (AT-02).",
    },
    {
        "title": "End-Term Theory Exams Begin",
        "event_date": date(2026, 12, 14),
        "event_type": "Exam",
        "status": "Planned",
        "expected_impact_pct": 14.0,
        "impact_basis": "Exam-week historical uplift",
        "affected_meal_slots": "Lunch,Snacks",
        "description": "Higher lunch and snack consumption between exam sessions.",
    },
    {
        "title": "Winter Alumni Meet",
        "event_date": date(2026, 12, 18),
        "event_type": "Campus Event",
        "status": "Planned",
        "expected_impact_pct": 22.0,
        "impact_basis": "Alumni campus visit historical uplift",
        "affected_meal_slots": "Lunch,Snacks",
        "description": "Visiting alumni and faculty luncheon increasing afternoon demand.",
    },
    {
        "title": "Year-End Cultural Evening",
        "event_date": date(2026, 12, 22),
        "event_type": "Special",
        "status": "Planned",
        "expected_impact_pct": 25.0,
        "impact_basis": "Campus celebration evening uplift",
        "affected_meal_slots": "Snacks,Dinner",
        "description": "Student cultural showcase driving higher evening snack and dinner turnout.",
    },
]


def generate_dataset(seed: int = 20261012, data_dir: Path = Path("data")) -> Tuple[List[Dict], List[Dict]]:
    rng = np.random.default_rng(seed=seed)
    event_by_date = {ev["event_date"]: ev for ev in SEED_EVENTS}

    dow_multipliers = {
        0: 1.04,  # Mon
        1: 1.08,  # Tue
        2: 1.05,  # Wed
        3: 1.02,  # Thu
        4: 1.12,  # Fri
        5: 0.72,  # Sat
        6: 0.54,  # Sun
    }

    start_date = date(2026, 10, 12)
    end_date = date(2026, 12, 4)  # 54 synthetic days (Dec 5-6 remain raw observed_spot)

    synthetic_rows: List[Dict] = []
    ground_truth_rows: List[Dict] = []

    current = start_date
    while current <= end_date:
        ev = event_by_date.get(current)
        is_closure = ev is not None and ev["event_type"] == "Closure"
        is_holiday = ev is not None and ev["event_type"] == "Holiday"
        is_exam = ev is not None and ev["event_type"] == "Exam"
        is_campus_event = ev is not None and ev["event_type"] == "Campus Event"
        is_weekend = current.weekday() >= 5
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

        affected_slots = (
            set(ev["affected_meal_slots"].split(","))
            if ev and ev["affected_meal_slots"] != "All"
            else {"Breakfast", "Lunch", "Snacks", "Dinner"}
        )

        for item in SEED_ITEMS:
            slot_affected = item["meal_slot"] in affected_slots
            item_event_flag = bool((is_campus_event or is_exam) and slot_affected)

            if is_closure:
                prepared = 0
                sold = 0
                leftover = 0
                other_disp = 0
                true_demand = 0
                stock_out = False
                stock_out_time = None
                notes = "Manual closure day (NFR-03): Electrical maintenance."
            else:
                base = item["base_demand"]
                mult = dow_multipliers[current.weekday()]
                if is_campus_event and slot_affected:
                    mult *= 1.0 + ev["expected_impact_pct"] / 100.0
                elif is_exam and slot_affected:
                    mult *= 1.0 + ev["expected_impact_pct"] / 100.0
                elif is_holiday:
                    mult *= 0.45

                if is_surprise_day and item["item_code"] in {"ITEM-004", "ITEM-006", "ITEM-001"}:
                    mult *= 1.40

                noise = rng.normal(0.0, base * 0.08)
                true_demand = max(item["min_prep_qty"], int(round(base * mult + noise)))

                # Kitchen prep targets ~1.07x expected baseline so stock-out rate is ~14-18% overall,
                # while best-selling Chicken Biryani (ITEM-004) & Masala Dosa (ITEM-001) are tighter on peak days.
                expected_base = base * dow_multipliers[current.weekday()]
                if is_campus_event and slot_affected:
                    expected_base *= 1.12
                elif is_exam and slot_affected:
                    expected_base *= 1.08
                elif is_holiday:
                    expected_base *= 0.48

                prep_buffer = 1.11
                if item["item_code"] == "ITEM-004":
                    prep_buffer = 0.97 if current.weekday() in (1, 4) else 1.03
                elif item["item_code"] == "ITEM-001":
                    prep_buffer = 1.03 if current.weekday() in (0, 4) else 1.09

                prep_noise = rng.normal(0.0, 4.0)
                prepared = int(round(expected_base * prep_buffer + prep_noise))
                prepared = max(item["min_prep_qty"], min(item["max_prep_capacity"], prepared))

                other_disp = 4 if (current == date(2026, 11, 22) and item["item_code"] == "ITEM-005") else 0
                available = max(0, prepared - other_disp)

                if true_demand >= available:
                    sold = available
                    leftover = 0
                    stock_out = True
                    stock_out_time = (
                        "13:15" if item["meal_slot"] == "Lunch" else ("09:45" if item["meal_slot"] == "Breakfast" else "17:20")
                    )
                else:
                    sold = true_demand
                    leftover = available - sold
                    stock_out = False
                    stock_out_time = None

                notes = ""
                if is_surprise_day and item["item_code"] in {"ITEM-004", "ITEM-006", "ITEM-001"}:
                    notes = "Surprising demand spike: sudden afternoon rain + unscheduled club showcase."
                elif other_disp > 0:
                    notes = "4 units discarded due to container spill (documented disposal)."

            is_censored = bool(stock_out and not is_closure and prepared > 0)
            synthetic_rows.append(
                {
                    "service_date": current.isoformat(),
                    "meal_slot": item["meal_slot"],
                    "item_id": item["item_code"],
                    "item_name": item["name"],
                    "units_prepared": prepared,
                    "units_sold": sold,
                    "leftover_units": leftover,
                    "other_disposal_units": other_disp,
                    "stock_out_flag": stock_out,
                    "stock_out_time": stock_out_time or "",
                    "is_censored": is_censored,
                    "price_band": item["price_band"],
                    "event_flag": item_event_flag,
                    "day_type": day_type,
                    "is_closure_day": is_closure,
                    "data_source": "synthetic",
                    "notes": notes,
                }
            )
            ground_truth_rows.append(
                {
                    "service_date": current.isoformat(),
                    "meal_slot": item["meal_slot"],
                    "item_code": item["item_code"],
                    "true_demand": true_demand,
                    "units_sold": sold,
                    "is_censored": is_censored,
                    "is_closure_day": is_closure,
                }
            )
        current += timedelta(days=1)

    synth_path = data_dir / "synthetic" / "canteen_synthetic_demand.csv"
    gt_path = data_dir / "synthetic" / "_ground_truth_demand.csv"
    synth_path.parent.mkdir(parents=True, exist_ok=True)
    _write_csv(synth_path, synthetic_rows)
    _write_csv(gt_path, ground_truth_rows)

    non_closure = [r for r in synthetic_rows if not r["is_closure_day"]]
    cens_count = sum(1 for r in non_closure if r["is_censored"])
    print(f"Generated {len(synthetic_rows)} synthetic rows ({cens_count}/{len(non_closure)} = {cens_count/len(non_closure)*100:.1f}% censored).")
    return synthetic_rows, ground_truth_rows


def _write_csv(path: Path, rows: List[Dict]) -> None:
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    generate_dataset()
