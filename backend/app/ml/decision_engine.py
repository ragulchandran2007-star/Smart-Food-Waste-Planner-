import math
from typing import Dict, Optional, Tuple
from scipy.stats import norm

from backend.app.models.entities import CostAssumption, FoodItem, Prediction


def _infer_sigma(predicted_demand: float, lower_bound: float, upper_bound: float) -> float:
    """
    Infer demand standard deviation from the 80% conformal interval [lower, upper].
    For an 80% normal interval, width = 2 * 1.2816 * sigma.
    """
    width = max(2.0, upper_bound - lower_bound)
    sigma = width / (2.0 * 1.28155)
    return max(2.0, sigma)


def compute_newsvendor_expectations(
    qty: int,
    mu: float,
    sigma: float,
    unit_prep_cost: float,
    unit_margin: float,
    shortage_penalty_per_unit: float,
    waste_disposal_cost: float,
) -> Dict[str, float]:
    """
    Analytical Newsvendor expected leftover, expected shortage, and expected costs
    assuming demand D ~ Normal(mu, sigma) truncated at 0.
    """
    if mu <= 0.0 and qty == 0:
        return {
            "expected_leftover": 0.0,
            "expected_shortage": 0.0,
            "expected_waste_cost": 0.0,
            "expected_lost_sales_cost": 0.0,
            "expected_total_cost": 0.0,
        }

    z = (qty - mu) / sigma
    pdf_z = norm.pdf(z)
    cdf_z = norm.cdf(z)

    # E[max(0, D - Q)] = sigma * (pdf(z) - z * (1 - cdf(z)))
    exp_shortage = max(0.0, sigma * (pdf_z - z * (1.0 - cdf_z)))
    # E[max(0, Q - D)] = (Q - mu) + E[max(0, D - Q)]
    exp_leftover = max(0.0, (qty - mu) + exp_shortage)

    c_overage = unit_prep_cost + waste_disposal_cost
    c_underage = unit_margin + shortage_penalty_per_unit

    exp_waste_cost = exp_leftover * c_overage
    exp_lost_sales_cost = exp_shortage * c_underage
    exp_total_cost = exp_waste_cost + exp_lost_sales_cost

    return {
        "expected_leftover": round(exp_leftover, 2),
        "expected_shortage": round(exp_shortage, 2),
        "expected_waste_cost": round(exp_waste_cost, 2),
        "expected_lost_sales_cost": round(exp_lost_sales_cost, 2),
        "expected_total_cost": round(exp_total_cost, 2),
    }


def recommend_preparation_quantity(
    item: FoodItem,
    prediction: Prediction,
    assumption: CostAssumption,
    policy_name: str = "Balanced",
    shortage_penalty_override: Optional[float] = None,
) -> Dict[str, object]:
    """
    Phase 5 + NFR-01: Recommend whole-number preparation quantity using Newsvendor
    critical ratio combined with policy service-level bounds and food-safety/shelf-life caps.
    """
    mu = float(prediction.predicted_demand)
    if mu <= 0.0:
        return {
            "recommended_qty": 0,
            "shortage_penalty_used": float(shortage_penalty_override if shortage_penalty_override is not None else assumption.shortage_penalty_per_unit),
            "expected_leftover": 0.0,
            "expected_shortage": 0.0,
            "expected_waste_cost": 0.0,
            "expected_lost_sales_cost": 0.0,
            "expected_total_cost": 0.0,
            "explanation": "Predicted demand is 0 (closure or inactive service); recommended preparation is 0 units.",
        }

    sigma = _infer_sigma(mu, float(prediction.lower_bound), float(prediction.upper_bound))
    unit_prep_cost = float(item.preparation_cost)
    unit_margin = max(1.0, float(item.selling_price) - unit_prep_cost)
    shortage_penalty = float(
        shortage_penalty_override if shortage_penalty_override is not None else assumption.shortage_penalty_per_unit
    )
    waste_disposal = float(assumption.waste_disposal_cost_per_unit)

    c_overage = unit_prep_cost + waste_disposal
    c_underage = unit_margin + shortage_penalty
    critical_ratio = c_underage / (c_underage + c_overage)

    # Policy adjustment around the Newsvendor critical ratio:
    # Conservative caps service level near conservative_service_level (waste-averse)
    # Balanced uses the cost-optimal Newsvendor critical ratio (blended with balanced target)
    # High-Demand boosts toward high_demand_service_level (stock-out-averse)
    if policy_name == "Conservative":
        target_fractile = min(critical_ratio, float(assumption.conservative_service_level))
    elif policy_name == "High-Demand":
        target_fractile = max(critical_ratio, float(assumption.high_demand_service_level))
    else:
        target_fractile = critical_ratio

    # NFR-01: Food-safety & perishability constraint:
    # High-perishability items (shelf_life <= 4h) cannot exceed 92% fractile or upper_bound + 5% safety cap
    if item.perishability == "High" and item.shelf_life_hours <= 4.0:
        target_fractile = min(target_fractile, 0.88)

    target_fractile = max(0.15, min(0.96, target_fractile))
    z_star = norm.ppf(target_fractile)
    raw_qty = mu + z_star * sigma

    # Enforce operational & food-safety bounds
    qty = int(round(raw_qty))
    qty = max(item.min_prep_qty, min(item.max_prep_capacity, qty))

    if item.perishability == "High" and item.shelf_life_hours <= 4.0:
        safety_cap = int(math.ceil(prediction.upper_bound * 1.05))
        qty = min(qty, max(item.min_prep_qty, safety_cap))

    expectations = compute_newsvendor_expectations(
        qty=qty,
        mu=mu,
        sigma=sigma,
        unit_prep_cost=unit_prep_cost,
        unit_margin=unit_margin,
        shortage_penalty_per_unit=shortage_penalty,
        waste_disposal_cost=waste_disposal,
    )

    explanation = (
        f"Policy={policy_name} | Newsvendor critical ratio={critical_ratio:.2f} "
        f"(Cu=Rs.{c_underage:.1f} [margin+penalty], Co=Rs.{c_overage:.1f} [prep+disposal]) -> "
        f"Target service fractile={target_fractile:.2f}. "
        f"Bounded by [{item.min_prep_qty}, {item.max_prep_capacity}] & {item.perishability} perishability ({item.shelf_life_hours}h shelf life)."
    )

    return {
        "recommended_qty": qty,
        "shortage_penalty_used": shortage_penalty,
        **expectations,
        "explanation": explanation,
    }
