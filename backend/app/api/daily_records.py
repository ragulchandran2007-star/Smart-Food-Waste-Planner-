import csv
import io
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.rate_limit import rate_limit_upload
from backend.app.core.security import get_current_user, require_manager
from backend.app.database.session import get_db
from backend.app.ml.feature_cache import invalidate_feature_cache
from backend.app.models.entities import DailyRecord, DataImportJob, FoodItem, User
from backend.app.schemas.schemas import DailyRecordCreate, DailyRecordOut, DailyRecordUpdate
from backend.app.services.csv_service import (
    commit_csv_import,
    parse_and_validate_csv,
    sanitize_csv_cell,
)
from backend.app.services.reconciliation import (
    compute_reconciliation,
    detect_stock_out_censoring,
    log_audit,
)

router = APIRouter(prefix="/daily-records", tags=["Daily Records"])
settings = get_settings()


def _to_out(rec: DailyRecord, item: FoodItem) -> DailyRecordOut:
    return DailyRecordOut(
        id=rec.id,
        service_date=rec.service_date,
        meal_slot=rec.meal_slot,
        item_id=rec.item_id,
        item_name=item.name,
        item_code=item.item_code,
        units_prepared=rec.units_prepared,
        units_sold=rec.units_sold,
        leftover_units=rec.leftover_units,
        other_disposal_units=rec.other_disposal_units,
        reconciliation_status=rec.reconciliation_status,
        reconciliation_diff=rec.reconciliation_diff,
        stock_out_flag=rec.stock_out_flag,
        stock_out_time=rec.stock_out_time,
        is_censored=rec.is_censored,
        price_band=rec.price_band,
        event_flag=rec.event_flag,
        day_type=rec.day_type,
        is_closure_day=rec.is_closure_day,
        data_source=rec.data_source,
        notes=rec.notes,
        created_at=rec.created_at,
    )


@router.get("")
def list_daily_records(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    item_id: Optional[int] = None,
    meal_slot: Optional[str] = None,
    censored_only: bool = False,
    mismatch_only: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = (
        db.query(DailyRecord, FoodItem)
        .join(FoodItem, DailyRecord.item_id == FoodItem.id)
        .filter(DailyRecord.organization_id == current_user.organization_id)
    )
    if start_date:
        q = q.filter(DailyRecord.service_date >= start_date)
    if end_date:
        q = q.filter(DailyRecord.service_date <= end_date)
    if item_id:
        q = q.filter(DailyRecord.item_id == item_id)
    if meal_slot:
        q = q.filter(DailyRecord.meal_slot == meal_slot)
    if censored_only:
        q = q.filter(DailyRecord.is_censored == True)
    if mismatch_only:
        q = q.filter(DailyRecord.reconciliation_status != "matched")

    total = q.count()
    rows = (
        q.order_by(DailyRecord.service_date.desc(), DailyRecord.item_id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_to_out(rec, item) for rec, item in rows],
    }


@router.post("", response_model=DailyRecordOut, status_code=status.HTTP_201_CREATED)
def create_daily_record(
    payload: DailyRecordCreate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    item = db.query(FoodItem).filter(FoodItem.id == payload.item_id, FoodItem.organization_id == org_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Referenced food item not found.")

    dup = (
        db.query(DailyRecord)
        .filter(
            DailyRecord.organization_id == org_id,
            DailyRecord.service_date == payload.service_date,
            DailyRecord.meal_slot == payload.meal_slot,
            DailyRecord.item_id == payload.item_id,
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=400, detail="Record already exists for this date, meal slot, and item.")

    status_str, diff = compute_reconciliation(
        payload.units_prepared, payload.units_sold, payload.leftover_units, payload.other_disposal_units
    )
    censored = detect_stock_out_censoring(
        payload.units_prepared, payload.units_sold, payload.leftover_units, payload.stock_out_flag, payload.is_closure_day
    )

    rec = DailyRecord(
        organization_id=org_id,
        **payload.model_dump(),
        reconciliation_status=status_str,
        reconciliation_diff=diff,
        is_censored=censored,
    )
    db.add(rec)
    db.flush()
    log_audit(
        db,
        "CREATE_DAILY_RECORD",
        "DailyRecord",
        rec.id,
        f"{rec.service_date} {item.name}: prep={rec.units_prepared}, sold={rec.units_sold}, leftover={rec.leftover_units}, status={status_str}, censored={censored}.",
        actor=manager.username,
        organization_id=org_id,
    )
    db.commit()
    db.refresh(rec)
    invalidate_feature_cache(org_id)
    return _to_out(rec, item)


@router.put("/{record_id}", response_model=DailyRecordOut)
def update_daily_record(
    record_id: int,
    payload: DailyRecordUpdate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    rec = db.query(DailyRecord).filter(DailyRecord.id == record_id, DailyRecord.organization_id == org_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Daily record not found.")
    item = db.query(FoodItem).filter(FoodItem.id == rec.item_id, FoodItem.organization_id == org_id).first()

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)

    rec.reconciliation_status, rec.reconciliation_diff = compute_reconciliation(
        rec.units_prepared, rec.units_sold, rec.leftover_units, rec.other_disposal_units
    )
    rec.is_censored = detect_stock_out_censoring(
        rec.units_prepared, rec.units_sold, rec.leftover_units, rec.stock_out_flag, rec.is_closure_day
    )
    log_audit(db, "UPDATE_DAILY_RECORD", "DailyRecord", rec.id, f"Updated record {rec.service_date} {item.name} (closure={rec.is_closure_day}).", actor=manager.username, organization_id=org_id)
    db.commit()
    db.refresh(rec)
    invalidate_feature_cache(org_id)
    return _to_out(rec, item)


@router.delete("/{record_id}")
def delete_daily_record(
    record_id: int,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    rec = db.query(DailyRecord).filter(DailyRecord.id == record_id, DailyRecord.organization_id == org_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Daily record not found.")
    log_audit(
        db,
        "DELETE_DAILY_RECORD",
        "DailyRecord",
        rec.id,
        f"Deleted record {rec.service_date} (item_id={rec.item_id}, meal_slot={rec.meal_slot}).",
        actor=manager.username,
        organization_id=org_id,
    )
    db.delete(rec)
    db.commit()
    invalidate_feature_cache(org_id)
    return {"status": "deleted", "id": record_id}


@router.post("/import/preview", dependencies=[Depends(rate_limit_upload)])
async def preview_csv_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are permitted.")
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")
        chunks.append(chunk)
    content = b"".join(chunks)
    try:
        parsed = parse_and_validate_csv(db, content, file.filename, organization_id=manager.organization_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    # Return preview without all_valid_parsed bulk duplication in response
    return {k: v for k, v in parsed.items() if k != "all_valid_parsed"}


@router.post("/import/commit", dependencies=[Depends(rate_limit_upload)])
async def commit_csv_import_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are permitted.")
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_MB} MB limit.")
        chunks.append(chunk)
    content = b"".join(chunks)
    try:
        org_id = manager.organization_id
        parsed = parse_and_validate_csv(db, content, file.filename, organization_id=org_id)
        job = commit_csv_import(db, parsed, organization_id=org_id)
        invalidate_feature_cache(org_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "job_id": job.id,
        "filename": job.filename,
        "inserted_rows": job.inserted_rows,
        "skipped_duplicates": job.skipped_duplicates,
        "flagged_mismatches": job.flagged_mismatches,
        "error_rows": job.error_rows,
        "status": job.status,
    }


@router.get("/import/jobs")
def list_import_jobs(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    jobs = (
        db.query(DataImportJob)
        .filter(DataImportJob.organization_id == current_user.organization_id)
        .order_by(DataImportJob.created_at.desc())
        .limit(20)
        .all()
    )
    return jobs


@router.get("/export/csv")
def export_daily_records_csv(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    rows = (
        db.query(DailyRecord, FoodItem)
        .join(FoodItem, DailyRecord.item_id == FoodItem.id)
        .filter(DailyRecord.organization_id == current_user.organization_id)
        .order_by(DailyRecord.service_date.asc(), DailyRecord.item_id.asc())
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "service_date", "meal_slot", "item_id", "item_name", "units_prepared",
            "units_sold", "leftover_units", "other_disposal_units", "reconciliation_status",
            "reconciliation_diff", "stock_out_flag", "stock_out_time", "is_censored",
            "price_band", "event_flag", "day_type", "is_closure_day", "data_source", "notes",
        ]
    )
    for rec, item in rows:
        writer.writerow(
            [
                sanitize_csv_cell(rec.service_date.isoformat()),
                sanitize_csv_cell(rec.meal_slot),
                sanitize_csv_cell(item.item_code),
                sanitize_csv_cell(item.name),
                rec.units_prepared, rec.units_sold, rec.leftover_units, rec.other_disposal_units,
                sanitize_csv_cell(rec.reconciliation_status), rec.reconciliation_diff, rec.stock_out_flag,
                sanitize_csv_cell(rec.stock_out_time or ""), rec.is_censored, sanitize_csv_cell(rec.price_band),
                rec.event_flag, sanitize_csv_cell(rec.day_type), rec.is_closure_day,
                sanitize_csv_cell(rec.data_source), sanitize_csv_cell(rec.notes or ""),
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=reconciled_daily_ledger.csv"},
    )
