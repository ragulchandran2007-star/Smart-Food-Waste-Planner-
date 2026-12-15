import csv
import json
from datetime import date
from pathlib import Path
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.logging_config import logger
from backend.app.core.security import hash_password
from backend.app.database.session import SessionLocal
from backend.app.models.entities import (
    CostAssumption,
    DailyRecord,
    Event,
    FoodItem,
    Organization,
    User,
)
from backend.app.services.reconciliation import (
    compute_reconciliation,
    detect_stock_out_censoring,
    log_audit,
)
from scripts.generate_synthetic_data import SEED_EVENTS, SEED_ITEMS, generate_dataset

settings = get_settings()


def init_database(seed_if_empty: bool = False) -> None:
    """Seed demo/synthetic data only when explicitly enabled outside production.
    Schema creation and migrations are managed exclusively by Alembic.
    """
    if not seed_if_empty or not settings.is_demo_enabled:
        return

    db = SessionLocal()
    try:
        if db.query(Organization).count() == 0:
            db.add(Organization(id=1, name="Default Campus Canteen", slug="default-canteen"))
            db.commit()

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


def seed_items_and_records(db: Session, organization_id: int = 1, commit: bool = True) -> None:
    if db.query(CostAssumption).filter(CostAssumption.organization_id == organization_id).count() == 0:
        db.add(
            CostAssumption(
                organization_id=organization_id,
                name=f"Default Policy (org {organization_id})",
                shortage_penalty_per_unit=25.0,
                waste_disposal_cost_per_unit=3.0,
                conservative_service_level=0.50,
                balanced_service_level=0.72,
                high_demand_service_level=0.90,
                time_horizon_days=30,
                is_active=True,
            )
        )
        db.flush()

    item_by_code = {}
    for spec in SEED_ITEMS:
        item_data = {k: v for k, v in spec.items() if k != "base_demand"}
        obj = FoodItem(organization_id=organization_id, **item_data)
        db.add(obj)
        db.flush()
        item_by_code[obj.item_code] = obj

    for ev in SEED_EVENTS:
        db.add(Event(organization_id=organization_id, **ev))
    db.flush()

    data_dir = Path(settings.DATA_DIR)
    synth_csv = data_dir / "synthetic" / "canteen_synthetic_demand.csv"
    obs_csv = data_dir / "raw" / "observed_spot_counts.csv"

    # Generate transparent synthetic data if missing (never overwrite raw observed files)
    if not synth_csv.exists():
        generate_dataset(seed=20261012, data_dir=data_dir)

    synth_rows = _read_csv_rows(synth_csv)
    obs_rows = _read_csv_rows(obs_csv) if obs_csv.exists() else []

    record_objs = []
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

        record_objs.append(
            DailyRecord(
                organization_id=organization_id,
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

    if record_objs:
        db.bulk_save_objects(record_objs)

    log_audit(
        db,
        action="SEED_DATABASE",
        entity_type="System",
        entity_id="init",
        details=f"Seeded {len(item_by_code)} food items, {len(SEED_EVENTS)} events, {len(synth_rows)} synthetic rows, and {len(obs_rows)} observed spot-count rows.",
        actor="System",
        organization_id=organization_id,
    )
    if commit:
        db.commit()
    else:
        db.flush()
    try:
        _write_manifest(len(synth_rows), len(obs_rows), len(item_by_code))
    except Exception as exc:
        logger.warning("Could not write dataset manifest: %s", exc)


def _read_csv_rows(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_manifest(synth_count: int, obs_count: int, item_count: int) -> None:
    manifest_dir = Path(settings.DATA_DIR) / "manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "project_name": "Smart Canteen Food Waste Planner",
        "dataset_source": "Sample demand data (54 days) + 2 days of observed spot counts",
        "provenance_policy": "Synthetic records are explicitly tagged data_source='synthetic'; spot-count observations are tagged data_source='observed_spot'. Synthetic data is never presented as real observed canteen sales.",
        "license_and_permission": "Sample dataset for demonstration and testing. No personal customer data collected.",
        "date_range": {"start": "2026-10-12", "end": "2026-12-06", "total_days": 56},
        "item_count": item_count,
        "records": {
            "synthetic_rows": synth_count,
            "observed_spot_rows": obs_count,
            "total_rows": synth_count + obs_count,
        },
        "special_documented_days": [
            {"date": "2026-11-08", "type": "Closure", "reason": "Scheduled electrical maintenance closure"},
            {"date": "2026-11-18", "type": "Surprising Demand Day", "reason": "Sudden afternoon rain + unscheduled club showcase"},
            {"date": "2026-11-22", "type": "Other Disposal", "reason": "4 units of Paneer Butter Masala Bowl discarded due to container spill"},
        ],
    }
    with open(manifest_dir / "data_source_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
