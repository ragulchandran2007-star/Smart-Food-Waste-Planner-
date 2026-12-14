import csv
import io
import json
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from backend.app.models.entities import DailyRecord, DataImportJob, FoodItem
from backend.app.services.reconciliation import (
    compute_reconciliation,
    detect_stock_out_censoring,
    log_audit,
)

REQUIRED_CSV_COLUMNS = {
    "service_date",
    "meal_slot",
    "item_id",
    "units_prepared",
    "units_sold",
    "leftover_units",
}


def sanitize_csv_cell(value: Any) -> str:
    """Prevent CSV formula injection (=, +, -, @, tab, CR) in exported spreadsheets."""
    s = "" if value is None else str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{s}"
    return s


def _parse_bool(val: Any) -> bool:
    if isinstance(val, bool):
        return val
    s = str(val).strip().lower()
    return s in {"1", "true", "yes", "y"}


def parse_and_validate_csv(
    db: Session,
    content_bytes: bytes,
    filename: str,
    column_mapping: Optional[Dict[str, str]] = None,
    organization_id: int = 1,
) -> Dict[str, Any]:
    text = content_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file is empty or missing a header row.")

    headers = [h.strip() for h in reader.fieldnames]
    mapping = column_mapping or {h: h for h in headers}

    # Invert mapping or apply mapping: mapping maps target_field -> csv_column_name
    items_by_code = {it.item_code: it for it in db.query(FoodItem).filter(FoodItem.organization_id == organization_id).all()}
    items_by_id = {str(it.id): it for it in items_by_code.values()}
    existing_keys = {
        (r.service_date, r.meal_slot, r.item_id)
        for r in db.query(DailyRecord.service_date, DailyRecord.meal_slot, DailyRecord.item_id)
        .filter(DailyRecord.organization_id == organization_id)
        .all()
    }

    preview_rows = []
    errors = []
    duplicates = 0
    mismatches = 0
    valid_count = 0

    for row_idx, raw_row in enumerate(reader, start=2):
        norm_row = {}
        for target_key in [
            "service_date", "meal_slot", "item_id", "units_prepared", "units_sold",
            "leftover_units", "other_disposal_units", "stock_out_flag", "stock_out_time",
            "price_band", "event_flag", "day_type", "is_closure_day", "data_source", "notes",
        ]:
            src_col = mapping.get(target_key, target_key)
            norm_row[target_key] = raw_row.get(src_col, "").strip() if raw_row.get(src_col) is not None else ""

        missing = [c for c in REQUIRED_CSV_COLUMNS if norm_row.get(c, "") == ""]
        if missing:
            errors.append({"row": row_idx, "error": f"Missing required fields: {', '.join(missing)}"})
            continue

        try:
            svc_date = date.fromisoformat(norm_row["service_date"])
        except ValueError:
            errors.append({"row": row_idx, "error": f"Invalid ISO date '{norm_row['service_date']}' (expected YYYY-MM-DD)"})
            continue

        meal_slot = norm_row["meal_slot"]
        if meal_slot not in {"Breakfast", "Lunch", "Snacks", "Dinner"}:
            errors.append({"row": row_idx, "error": f"Invalid meal_slot '{meal_slot}'"})
            continue

        item_key = norm_row["item_id"]
        food_item = items_by_code.get(item_key) or items_by_id.get(item_key)
        if not food_item:
            errors.append({"row": row_idx, "error": f"Unknown item_id/code '{item_key}'"})
            continue

        try:
            prep = int(norm_row["units_prepared"])
            sold = int(norm_row["units_sold"])
            leftover = int(norm_row["leftover_units"])
            other_disp = int(norm_row["other_disposal_units"] or 0)
            if prep < 0 or sold < 0 or leftover < 0 or other_disp < 0:
                raise ValueError("Negative quantities not allowed")
        except ValueError as exc:
            errors.append({"row": row_idx, "error": f"Invalid integer quantity: {exc}"})
            continue

        is_dup = (svc_date, meal_slot, food_item.id) in existing_keys
        if is_dup:
            duplicates += 1
        else:
            existing_keys.add((svc_date, meal_slot, food_item.id))

        rec_status, rec_diff = compute_reconciliation(prep, sold, leftover, other_disp)
        if rec_status == "mismatch":
            mismatches += 1

        stock_out = _parse_bool(norm_row["stock_out_flag"])
        is_closure = _parse_bool(norm_row["is_closure_day"])
        is_censored = detect_stock_out_censoring(prep, sold, leftover, stock_out, is_closure)

        valid_count += 1
        preview_rows.append(
            {
                "row": row_idx,
                "service_date": svc_date.isoformat(),
                "meal_slot": meal_slot,
                "item_db_id": food_item.id,
                "item_code": food_item.item_code,
                "item_name": food_item.name,
                "units_prepared": prep,
                "units_sold": sold,
                "leftover_units": leftover,
                "other_disposal_units": other_disp,
                "reconciliation_status": rec_status,
                "reconciliation_diff": rec_diff,
                "stock_out_flag": stock_out,
                "stock_out_time": norm_row["stock_out_time"] or None,
                "is_censored": is_censored,
                "price_band": norm_row["price_band"] or food_item.price_band,
                "event_flag": _parse_bool(norm_row["event_flag"]),
                "day_type": norm_row["day_type"] or ("Weekend" if svc_date.weekday() >= 5 else "Weekday"),
                "is_closure_day": is_closure,
                "data_source": norm_row["data_source"] or "csv_import",
                "notes": norm_row["notes"] or None,
                "is_duplicate": is_dup,
            }
        )

    return {
        "filename": filename,
        "headers": headers,
        "total_rows": valid_count + len(errors),
        "valid_rows": valid_count,
        "error_rows": len(errors),
        "duplicate_rows": duplicates,
        "mismatch_rows": mismatches,
        "errors": errors[:50],
        "preview": preview_rows[:100],
        "all_valid_parsed": preview_rows,
    }


def commit_csv_import(db: Session, parsed_result: Dict[str, Any], organization_id: int = 1) -> DataImportJob:
    rows = parsed_result["all_valid_parsed"]
    inserted = 0
    skipped_dup = 0
    flagged_mismatch = 0
    cleaning_notes = []

    for r in rows:
        if r["is_duplicate"]:
            skipped_dup += 1
            cleaning_notes.append(f"Row {r['row']}: Skipped duplicate ({r['service_date']}, {r['meal_slot']}, {r['item_code']}).")
            continue

        if r["reconciliation_status"] == "mismatch":
            flagged_mismatch += 1
            cleaning_notes.append(
                f"Row {r['row']}: Flagged reconciliation mismatch (diff={r['reconciliation_diff']}) without altering source counts."
            )

        rec = DailyRecord(
            organization_id=organization_id,
            service_date=date.fromisoformat(r["service_date"]),
            meal_slot=r["meal_slot"],
            item_id=r["item_db_id"],
            units_prepared=r["units_prepared"],
            units_sold=r["units_sold"],
            leftover_units=r["leftover_units"],
            other_disposal_units=r["other_disposal_units"],
            reconciliation_status=r["reconciliation_status"],
            reconciliation_diff=r["reconciliation_diff"],
            stock_out_flag=r["stock_out_flag"],
            stock_out_time=r["stock_out_time"],
            is_censored=r["is_censored"],
            price_band=r["price_band"],
            event_flag=r["event_flag"],
            day_type=r["day_type"],
            is_closure_day=r["is_closure_day"],
            data_source=r["data_source"],
            notes=r["notes"],
        )
        db.add(rec)
        inserted += 1

    job = DataImportJob(
        organization_id=organization_id,
        filename=parsed_result["filename"],
        total_rows=parsed_result["total_rows"],
        inserted_rows=inserted,
        skipped_duplicates=skipped_dup,
        flagged_mismatches=flagged_mismatch,
        error_rows=parsed_result["error_rows"],
        cleaning_log_json=json.dumps(cleaning_notes[:100]),
        status="Completed",
    )
    db.add(job)
    log_audit(
        db,
        action="CSV_IMPORT",
        entity_type="DailyRecord",
        entity_id=parsed_result["filename"],
        details=f"Imported {inserted} rows, skipped {skipped_dup} duplicates, flagged {flagged_mismatch} mismatches.",
    )
    db.commit()
    db.refresh(job)
    return job


def generate_pdf_report_bytes(title: str, subtitle: str, headers: List[str], rows: List[List[str]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, topMargin=36, bottomMargin=36, leftMargin=32, rightMargin=32)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("<b>Smart Canteen Food Waste Planner</b>", styles["Title"]),
        Paragraph(f"<b>{title}</b>", styles["Heading2"]),
        Paragraph(subtitle, styles["Normal"]),
        Spacer(1, 14),
    ]

    table_data = [headers] + rows[:120]
    t = Table(table_data, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101828")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(t)
    doc.build(elements)
    return buf.getvalue()
