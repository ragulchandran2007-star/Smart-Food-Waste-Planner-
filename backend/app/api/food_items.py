from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.security import get_current_user, require_manager
from backend.app.database.session import get_db
from backend.app.ml.feature_cache import invalidate_feature_cache
from backend.app.models.entities import DailyRecord, FoodItem, ManagerOverride, Prediction, PreparationPlan, User
from backend.app.schemas.schemas import FoodItemCreate, FoodItemOut, FoodItemUpdate
from backend.app.services.reconciliation import log_audit

router = APIRouter(prefix="/food-items", tags=["Food Items"])


@router.get("", response_model=List[FoodItemOut])
def list_food_items(
    search: Optional[str] = None,
    meal_slot: Optional[str] = None,
    perishability: Optional[str] = None,
    active_only: bool = False,
    sort_by: str = Query("id", pattern="^(id|name|selling_price|preparation_cost|meal_slot)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = db.query(FoodItem).filter(FoodItem.organization_id == current_user.organization_id)
    if active_only:
        q = q.filter(FoodItem.is_active == True)
    if meal_slot:
        q = q.filter(FoodItem.meal_slot == meal_slot)
    if perishability:
        q = q.filter(FoodItem.perishability == perishability)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((FoodItem.name.ilike(like)) | (FoodItem.item_code.ilike(like)) | (FoodItem.category.ilike(like)))
    sort_col = getattr(FoodItem, sort_by)
    return q.order_by(sort_col.asc()).all()


@router.post("", response_model=FoodItemOut, status_code=status.HTTP_201_CREATED)
def create_food_item(
    payload: FoodItemCreate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    code_clean = payload.item_code.strip()
    name_clean = payload.name.strip()
    cat_clean = payload.category.strip()
    if (
        db.query(FoodItem)
        .filter(
            FoodItem.organization_id == org_id,
            (func.lower(FoodItem.item_code) == code_clean.lower()) | (func.lower(FoodItem.name) == name_clean.lower()),
        )
        .first()
    ):
        raise HTTPException(status_code=400, detail="Food item with this code or name already exists.")
    data = payload.model_dump()
    data["item_code"] = code_clean
    data["name"] = name_clean
    data["category"] = cat_clean
    item = FoodItem(organization_id=org_id, **data)
    db.add(item)
    db.flush()
    log_audit(db, "CREATE_FOOD_ITEM", "FoodItem", item.item_code, f"Created {item.name} ({item.meal_slot}).", actor=manager.username, organization_id=org_id)
    db.commit()
    db.refresh(item)
    invalidate_feature_cache(org_id)
    return item


@router.get("/{item_id}", response_model=FoodItemOut)
def get_food_item(item_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    item = db.query(FoodItem).filter(FoodItem.id == item_id, FoodItem.organization_id == current_user.organization_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Food item not found.")
    return item


@router.put("/{item_id}", response_model=FoodItemOut)
def update_food_item(
    item_id: int,
    payload: FoodItemUpdate,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    item = db.query(FoodItem).filter(FoodItem.id == item_id, FoodItem.organization_id == org_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Food item not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()
        dup_name = (
            db.query(FoodItem)
            .filter(
                FoodItem.organization_id == org_id,
                FoodItem.id != item_id,
                func.lower(FoodItem.name) == updates["name"].lower(),
            )
            .first()
        )
        if dup_name:
            raise HTTPException(status_code=400, detail="Another food item with this name already exists.")
    if "category" in updates and updates["category"] is not None:
        updates["category"] = updates["category"].strip()
    for k, v in updates.items():
        setattr(item, k, v)
    if item.min_prep_qty > item.max_prep_capacity:
        raise HTTPException(status_code=400, detail="min_prep_qty cannot exceed max_prep_capacity.")
    if item.preparation_cost >= item.selling_price:
        raise HTTPException(status_code=400, detail="preparation_cost must be less than selling_price.")
    log_audit(db, "UPDATE_FOOD_ITEM", "FoodItem", item.item_code, f"Updated {item.name}: {list(updates.keys())}.", actor=manager.username, organization_id=org_id)
    db.commit()
    db.refresh(item)
    invalidate_feature_cache(org_id)
    return item


@router.delete("/{item_id}")
def deactivate_or_delete_food_item(
    item_id: int,
    hard_delete: bool = False,
    db: Session = Depends(get_db),
    manager: User = Depends(require_manager),
):
    org_id = manager.organization_id
    item = db.query(FoodItem).filter(FoodItem.id == item_id, FoodItem.organization_id == org_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Food item not found.")
    if hard_delete:
        has_history = (
            db.query(DailyRecord).filter(DailyRecord.item_id == item.id).first() is not None
            or db.query(Prediction).filter(Prediction.item_id == item.id).first() is not None
            or db.query(PreparationPlan).filter(PreparationPlan.item_id == item.id).first() is not None
            or db.query(ManagerOverride).filter(ManagerOverride.item_id == item.id).first() is not None
        )
        if has_history:
            raise HTTPException(
                status_code=400,
                detail="Menu items with historical records can only be deactivated.",
            )
        db.delete(item)
        log_audit(db, "DELETE_FOOD_ITEM", "FoodItem", item.item_code, f"Deleted {item.name}.", actor=manager.username, organization_id=org_id)
    else:
        item.is_active = False
        log_audit(db, "DEACTIVATE_FOOD_ITEM", "FoodItem", item.item_code, f"Deactivated {item.name}.", actor=manager.username, organization_id=org_id)
    db.commit()
    invalidate_feature_cache(org_id)
    return {"status": "ok", "item_id": item_id, "hard_delete": hard_delete}
