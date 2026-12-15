from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user, require_manager
from backend.app.database.session import get_db
from backend.app.ml.feature_cache import invalidate_feature_cache
from backend.app.models.entities import Event, User
from backend.app.schemas.schemas import EventCreate, EventOut, EventUpdate
from backend.app.services.reconciliation import log_audit

router = APIRouter(prefix="/events", tags=["Events"])


@router.get("", response_model=list[EventOut])
def list_events(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    status_filter: str | None = None,
):
    q = db.query(Event).filter(Event.organization_id == current_user.organization_id)
    if status_filter:
        q = q.filter(Event.status == status_filter)
    return q.order_by(Event.event_date.asc()).all()


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreate,
    db: Annotated[Session, Depends(get_db)],
    manager: Annotated[User, Depends(require_manager)],
):
    org_id = manager.organization_id
    ev = Event(organization_id=org_id, **payload.model_dump())
    db.add(ev)
    db.flush()
    log_audit(db, "CREATE_EVENT", "Event", ev.id, f"Added {ev.event_type} '{ev.title}' on {ev.event_date}.", actor=manager.username, organization_id=org_id)
    db.commit()
    db.refresh(ev)
    invalidate_feature_cache(org_id)
    return ev


@router.put("/{event_id}", response_model=EventOut)
def update_event(
    event_id: int,
    payload: EventUpdate,
    db: Annotated[Session, Depends(get_db)],
    manager: Annotated[User, Depends(require_manager)],
):
    org_id = manager.organization_id
    ev = db.query(Event).filter(Event.id == event_id, Event.organization_id == org_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(ev, k, v)
    log_audit(db, "UPDATE_EVENT", "Event", ev.id, f"Updated event '{ev.title}' (status={ev.status}, date={ev.event_date}).", actor=manager.username, organization_id=org_id)
    db.commit()
    db.refresh(ev)
    invalidate_feature_cache(org_id)
    return ev


@router.post("/{event_id}/cancel", response_model=EventOut)
def cancel_event(
    event_id: int,
    db: Annotated[Session, Depends(get_db)],
    manager: Annotated[User, Depends(require_manager)],
):
    """Cancel a planned event so demand forecasts & prep plans respond."""
    org_id = manager.organization_id
    ev = db.query(Event).filter(Event.id == event_id, Event.organization_id == org_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found.")
    ev.status = "Cancelled"
    log_audit(db, "CANCEL_EVENT", "Event", ev.id, f"Cancelled event '{ev.title}' on {ev.event_date}.", actor=manager.username, organization_id=org_id)
    db.commit()
    db.refresh(ev)
    invalidate_feature_cache(org_id)
    return ev


@router.delete("/{event_id}")
def delete_event(
    event_id: int,
    db: Annotated[Session, Depends(get_db)],
    manager: Annotated[User, Depends(require_manager)],
):
    org_id = manager.organization_id
    ev = db.query(Event).filter(Event.id == event_id, Event.organization_id == org_id).first()
    if not ev:
        raise HTTPException(status_code=404, detail="Event not found.")
    log_audit(
        db,
        "DELETE_EVENT",
        "Event",
        ev.id,
        f"Deleted event '{ev.title}' on {ev.event_date}.",
        actor=manager.username,
        organization_id=org_id,
    )
    db.delete(ev)
    db.commit()
    invalidate_feature_cache(org_id)
    return {"status": "deleted", "id": event_id}
