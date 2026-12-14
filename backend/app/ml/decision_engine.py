"""
Empirical Newsvendor Decision Engine (FR-03, FR-05, NFR-01)

Uses empirical split-conformal residual distributions D = max(0, mu + r_k)
instead of assuming Gaussian normality from [lower, upper] bounds.
"""
from typing import Dict, List, Optional, Sequence
import numpy as np

from backend.app.ml.food_safety import apply_food_safety_constraints
from backend.app.models.entities import CostAssumption, FoodItem, Prediction


def _fallback_empirical_residuals(
    predicted_demand: float, lower_bound: float, upper_bound: float, n_grid: int = 41
) -> np.ndarray:
    """
    When raw calibration residuals are not passed, construct an asymmetric empirical
    quantile grid spanning [lower_bound - mu, upper_bound - mu] (80% central mass)
    extended linearly to the 5th/95th tails.
    """
    low_r = float(lower_bound - predicted_demand)
    high_r = float(upper_bound - predicted_demand)
    # 10th to 90th percentile span -> extend slightly to 5th..95th
    q_probs = np.linspace(0.05, 0.95, n_grid)
    # Piecewise linear interpolation anchored at (0.10, low_r), (0.50, 0.0), (0.90, high_r)
    res = np.interp(q_probs, [0.05, 0.10, 0.50, 0.90, 0.95], [low_r * 1.2, low_r, 0.0, high_r, high_r * 1.2])
    return res


def compute_newsvendor_expectations(
    qty: int,
    mu: float,
    residuals: Sequence[float],
    unit_prep_cost: float,
    unit_margin: float,
    shortage_penalty_per_unit: float,
    waste_disposal_cost: float,
) -> Dict[str, float]:
    """
    Compute expected leftover, expected shortage, and expected costs directly
    over the empirical demand distribution D_k = max(0, mu + r_k).
    """
    if mu <= 0.0 and qty == 0:
        return {
            "expected_leftover": 0.0,
            "expected_shortage": 0.0,
            "expected_waste_cost": 0.0,
            "expected_lost_sales_cost": 0.0,
            "expected_total_cost": 0.0,
        }

    res_arr = np.asarray(residuals, dtype=float)
    demand_samples = np.maximum(0.0, mu + res_arr)

    exp_leftover = float(np.mean(np.maximum(0.0, qty - demand_samples)))
    exp_shortage = float(np.mean(np.maximum(0.0, demand_samples - qty)))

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


def compute_break_even_penalty(
    item: FoodItem,
    waste_disposal_cost: float,
    target_service_level: float = 0.72,
) -> float:
    """
    Compute the break-even shortage penalty p* where the Newsvendor critical ratio
    (margin + p*) / (margin + p* + prep_cost + disposal) equals `target_service_level`.
    """
    c_o = float(item.preparation_cost) + waste_disposal_cost
    margin = max(1.0, float(item.selling_price) - float(item.preparation_cost))
    # p* = (SL / (1 - SL)) * Co - margin
    p_star = (target_service_level / max(0.01, 1.0 - target_service_level)) * c_o - margin
    return round(max(0.0, p_star), 2)


def recommend_preparation_quantity(
    item: FoodItem,
    prediction: Prediction,
    assumption: CostAssumption,
    policy_name: str = "Balanced",
    shortage_penalty_override: Optional[float] = None,
    calibration_residuals: Optional[Sequence[float]] = None,
) -> Dict[str, object]:
    """
    Recommend whole-number preparation quantity using empirical Newsvendor quantile
    optimization + policy bounds + centralized NFR-01 food-safety constraints.
    """
    mu = float(prediction.predicted_demand)
    shortage_penalty = float(
        shortage_penalty_override if shortage_penalty_override is not None else assumption.shortage_penalty_per_unit
    )
    if mu <= 0.0:
        return {
            "recommended_qty": 0,
            "shortage_penalty_used": shortage_penalty,
            "expected_leftover": 0.0,
            "expected_shortage": 0.0,
            "expected_waste_cost": 0.0,
            "expected_lost_sales_cost": 0.0,
            "expected_total_cost": 0.0,
            "constraint_applied": "Closure / zero demand",
            "batch_suggestion": None,
            "explanation": "Predicted demand is 0 (closure or inactive service); recommended preparation is 0 units.",
        }

    residuals = (
        np.asarray(calibration_residuals, dtype=float)
        if calibration_residuals is not None and len(calibration_residuals) >= 5
        else _fallback_empirical_residuals(mu, float(prediction.lower_bound), float(prediction.upper_bound))
    )
    demand_samples = np.maximum(0.0, mu + residuals)

    unit_prep_cost = float(item.preparation_cost)
    unit_margin = max(1.0, float(item.selling_price) - unit_prep_cost)
    waste_disposal = float(assumption.waste_disposal_cost_per_unit)

    c_overage = unit_prep_cost + waste_disposal
    c_underage = unit_margin + shortage_penalty
    critical_ratio = c_underage / (c_underage + c_overage)

    if policy_name == "Conservative":
        target_fractile = min(critical_ratio, float(assumption.conservative_service_level))
    elif policy_name == "High-Demand":
        target_fractile = max(critical_ratio, float(assumption.high_demand_service_level))
    else:
        target_fractile = critical_ratio

    target_fractile = max(0.10, min(0.95, target_fractile))
    raw_qty = int(round(float(np.quantile(demand_samples, target_fractile))))

    safety = apply_food_safety_constraints(
        raw_qty=raw_qty,
        min_prep_qty=item.min_prep_qty,
        max_prep_capacity=item.max_prep_capacity,
        perishability=item.perishability,
        shelf_life_hours=item.shelf_life_hours,
        upper_bound=float(prediction.upper_bound),
    )

    expectations = compute_newsvendor_expectations(
        qty=safety.constrained_qty,
        mu=mu,
        residuals=residuals,
        unit_prep_cost=unit_prep_cost,
        unit_margin=unit_margin,
        shortage_penalty_per_unit=shortage_penalty,
        waste_disposal_cost=waste_disposal,
    )

    explanation = (
        f"Policy={policy_name} | Cost-balanced target ratio={critical_ratio:.2f} "
        f"(Shortage=Rs.{c_underage:.1f}, Over-prep=Rs.{c_overage:.1f}) -> Target service level={target_fractile:.2f}. "
        f"Constraint: {safety.constraint_applied}."
    )
    if safety.batch_suggestion:
        explanation += f" {safety.batch_suggestion}"

    return {
        "recommended_qty": safety.constrained_qty,
        "shortage_penalty_used": shortage_penalty,
        **expectations,
        "constraint_applied": safety.constraint_applied,
        "batch_suggestion": safety.batch_suggestion,
        "explanation": explanation,
    }
