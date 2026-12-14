from typing import Optional
from sqlalchemy.orm import Session

from backend.app.models.entities import AuditLog


def compute_reconciliation(
    units_prepared: int,
    units_sold: int,
    leftover_units: int,
    other_disposal_units: int = 0,
) -> tuple[str, int]:
    """
    FR-01: Check prepared = sold + leftover when no other disposal is documented.
    When other disposal is documented: prepared = sold + leftover + other_disposal.
    Returns (status, diff) where diff = units_prepared - (units_sold + leftover_units + other_disposal_units).
    """
    accounted = units_sold + leftover_units + other_disposal_units
    diff = units_prepared - accounted
    status = "matched" if diff == 0 else "mismatch"
    return status, diff


def detect_stock_out_censoring(
    units_prepared: int,
    units_sold: int,
    leftover_units: int,
    stock_out_flag: bool,
    is_closure_day: bool = False,
) -> bool:
    """
    FR-03: Identify stock-out observations where observed sales are right-censored
    (true unconstrained demand >= units_sold).
    """
    if is_closure_day or units_prepared == 0:
        return False
    if stock_out_flag:
        return True
    if units_prepared > 0 and units_sold >= units_prepared and leftover_units == 0:
        return True
    return False


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str],
    details: str,
    actor: str = "Canteen Manager",
    organization_id: int = 1,
) -> None:
    entry = AuditLog(
        organization_id=organization_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details,
        actor=actor,
    )
    db.add(entry)
