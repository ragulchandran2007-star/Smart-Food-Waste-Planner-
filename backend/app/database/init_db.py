import csv
import json
from datetime import date
from pathlib import Path
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.security import hash_password
from backend.app.database.session import Base, SessionLocal, engine
from backend.app.models.entities import (
    CostAssumption,
    DailyRecord,
    Event,
    FoodItem,
    User,
)
from backend.app.services.reconciliation import (
    compute_reconciliation,
    detect_stock_out_censoring,
    log_audit,
)
from scripts.generate_synthetic_data import SEED_EVENTS, SEED_ITEMS, generate_dataset

settings = get_settings()


def _ensure_auth_schema() -> None:
    """Safely add new auth columns to existing databases if they predate the auth upgrade."""
    insp = inspect(engine)
    if "users" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("users")}
        with engine.begin() as conn:
            if "email" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(160)"))
            if "full_name" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN full_name VARCHAR(120)"))
            if "auth_provider" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN auth_provider VARCHAR(32) NOT NULL DEFAULT 'local'"))
            if "email_verified" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT 0"))
            if "token_valid_after" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN token_valid_after DATETIME"))
            if "otp_verified_at" not in cols:
                conn.execute(text("ALTER TABLE users ADD COLUMN otp_verified_at DATETIME"))


def init_database(seed_if_empty: bool = True) -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_auth_schema()
    if not seed_if_empty:
        return

    db = SessionLocal()
    try:
        if settings.is_demo_enabled and settings.DEMO_MANAGER_USER and settings.DEMO_MANAGER_PASSWORD and db.query(User).count() == 0:
            db.add(
                User(
                    username=settings.DEMO_MANAGER_USER,
                    password_hash=hash_password(settings.DEMO_MANAGER_PASSWORD),
                    role="manager",
                    email_verified=True,
                    is_active=True,
                )
            )
            if settings.DEMO_VIEWER_USER and settings.DEMO_VIEWER_PASSWORD:
                db.add(
                    User(
                        username=settings.DEMO_VIEWER_USER,
                        password_hash=hash_password(settings.DEMO_VIEWER_PASSWORD),
                        role="viewer",
                        email_verified=True,
                        is_active=True,
                    )
                )
            db.commit()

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
    item_by_code = {}
    for spec in SEED_ITEMS:
        item_data = {k: v for k, v in spec.items() if k != "base_demand"}
        obj = FoodItem(**item_data)
        db.add(obj)
        db.flush()
        item_by_code[obj.item_code] = obj

    for ev in SEED_EVENTS:
        db.add(Event(**ev))
    db.flush()

    data_dir = Path(settings.DATA_DIR)
    synth_csv = data_dir / "synthetic" / "canteen_synthetic_demand.csv"
    obs_csv = data_dir / "raw" / "observed_spot_counts.csv"

    # Generate transparent synthetic data if missing (never overwrite raw observed files)
    if not synth_csv.exists():
        generate_dataset(seed=20261012, data_dir=data_dir)

    synth_rows = _read_csv_rows(synth_csv)
    obs_rows = _read_csv_rows(obs_csv) if obs_csv.exists() else []

    for r in synth_rows + obs_rows:
        item = item_by_code.get(r["item_id"])
        if not item:
            continue
        prep = int(r["units_prepared"])
        sold = int(r["units_sold"])
        leftover = int(r["leftover_units"])
        other_disp = int(r.get("other_disposal_units") or 0)
        stock_out = str(r["stock_out_flag"]).strip().lower() == "true"
        is_closure = str(r["is_closure_day"]).strip().lower() == "true"
        event_flag = str(r["event_flag"]).strip().lower() == "true"

        status, diff = compute_reconciliation(prep, sold, leftover, other_disp)
        censored = detect_stock_out_censoring(prep, sold, leftover, stock_out, is_closure)

        db.add(
            DailyRecord(
                service_date=date.fromisoformat(r["service_date"]),
                meal_slot=r["meal_slot"],
                item_id=item.id,
                units_prepared=prep,
                units_sold=sold,
                leftover_units=leftover,
                other_disposal_units=other_disp,
                reconciliation_status=status,
                reconciliation_diff=diff,
                stock_out_flag=stock_out,
                stock_out_time=r.get("stock_out_time") or None,
                is_censored=censored,
                price_band=r["price_band"],
                event_flag=event_flag,
                day_type=r["day_type"],
                is_closure_day=is_closure,
                data_source=r.get("data_source") or "synthetic",
                notes=r.get("notes") or None,
            )
        )

    log_audit(
        db,
        action="SEED_DATABASE",
        entity_type="System",
        entity_id="init",
        details=f"Seeded {len(item_by_code)} food items, {len(SEED_EVENTS)} events, {len(synth_rows)} synthetic rows, and {len(obs_rows)} observed spot-count rows.",
        actor="System",
    )
    db.commit()
    _write_manifest(len(synth_rows), len(obs_rows), len(item_by_code))


def _read_csv_rows(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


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
