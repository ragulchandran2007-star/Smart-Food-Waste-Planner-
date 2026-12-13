"""
Food-Safety & Shelf-Life Constraint Module (NFR-01)

Centralizes all food-safety, perishability, and capacity constraints so cost
optimization can never override shelf-life rules.
"""
import math
from dataclasses import dataclass
from typing import Optional


@dataclass
class SafetyConstraintResult:
    constrained_qty: int
    constraint_applied: str
    batch_suggestion: Optional[str]


def apply_food_safety_constraints(
    raw_qty: int,
    min_prep_qty: int,
    max_prep_capacity: int,
    perishability: str,
    shelf_life_hours: float,
    upper_bound: float,
) -> SafetyConstraintResult:
    """
    Enforce NFR-01 operational and food-safety bounds:
      1. Clamp to [min_prep_qty, max_prep_capacity].
      2. For High-perishability items with shelf_life_hours <= 4.0:
         - Hard cap at ceil(upper_bound * 1.05) to prevent unsafe holding.
         - Suggest preparing in two batches when constrained_qty >= 50.
      3. For Medium-perishability items with shelf_life_hours <= 5.0:
         - Hard cap at ceil(upper_bound * 1.15).
    """
    qty = max(min_prep_qty, min(max_prep_capacity, raw_qty))
    reasons = []

    if qty != raw_qty:
        if raw_qty < min_prep_qty:
            reasons.append(f"Raised to min_prep_qty ({min_prep_qty})")
        elif raw_qty > max_prep_capacity:
            reasons.append(f"Capped at max_prep_capacity ({max_prep_capacity})")

    if perishability == "High" and shelf_life_hours <= 4.0:
        safety_cap = max(min_prep_qty, int(math.ceil(upper_bound * 1.05)))
        if qty > safety_cap:
            qty = safety_cap
            reasons.append(f"NFR-01 High-perishability cap ({safety_cap} = 105% of upper bound for {shelf_life_hours}h shelf life)")
        else:
            reasons.append(f"High-perishability check passed ({shelf_life_hours}h shelf life)")
    elif perishability == "Medium" and shelf_life_hours <= 5.0:
        med_cap = max(min_prep_qty, int(math.ceil(upper_bound * 1.15)))
        if qty > med_cap:
            qty = med_cap
            reasons.append(f"NFR-01 Medium-perishability cap ({med_cap})")

    batch_suggestion = None
    if shelf_life_hours <= 4.0 and qty >= 50:
        half1 = qty // 2
        half2 = qty - half1
        batch_suggestion = f"Prepare in two batches ({half1} + {half2} units) due to {shelf_life_hours}h shelf life."

    constraint_text = "; ".join(reasons) if reasons else "Within capacity & shelf-life bounds"
    return SafetyConstraintResult(
        constrained_qty=qty,
        constraint_applied=constraint_text,
        batch_suggestion=batch_suggestion,
    )
