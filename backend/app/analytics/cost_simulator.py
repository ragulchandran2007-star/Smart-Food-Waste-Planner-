from datetime import timedelta
from typing import Any, Dict, List, Optional
import numpy as np
from scipy.stats import norm
from sqlalchemy.orm import Session

from backend.app.ml.decision_engine import compute_break_even_penalty
from backend.app.models.entities import (
    CostAssumption,
    DailyRecord,
    FoodItem,
    SimulationResult,
)


def run_three_policy_simulation(
    db: Session,
    shortage_penalty_per_unit: float = 25.0,
    waste_disposal_cost_per_unit: float = 3.0,
    horizon_days: int = 30,
    item_id: Optional[int] = None,
    save_results: bool = True,
    organization_id: int = 1,
) -> Dict[str, Any]:
    """
    Compare Conservative, Balanced, and High-Demand preparation policies
    over the last `horizon_days` of non-closure historical records.
    """
    assumption = (
        db.query(CostAssumption)
        .filter(CostAssumption.organization_id == organization_id, CostAssumption.is_active == True)
        .first()
    )
    cons_level = assumption.conservative_service_level if assumption else 0.50
    bal_default = assumption.balanced_service_level if assumption else 0.72
    high_level = assumption.high_demand_service_level if assumption else 0.90

    latest_rec = (
        db.query(DailyRecord)
        .filter(DailyRecord.organization_id == organization_id)
        .order_by(DailyRecord.service_date.desc())
        .first()
    )
    if not latest_rec:
        return {
            "horizon_days": horizon_days,
            "records_evaluated": 0,
            "shortage_penalty_per_unit": shortage_penalty_per_unit,
            "waste_disposal_cost_per_unit": waste_disposal_cost_per_unit,
            "policies": [],
            "item_breakdown": [],
        }

    cutoff = latest_rec.service_date - timedelta(days=horizon_days - 1)
    q = (
        db.query(DailyRecord, FoodItem)
        .join(FoodItem, DailyRecord.item_id == FoodItem.id)
        .filter(
            DailyRecord.organization_id == organization_id,
            DailyRecord.service_date >= cutoff,
            DailyRecord.is_closure_day == False,
        )
    )
    if item_id:
        q = q.filter(DailyRecord.item_id == item_id)
    rows = q.order_by(DailyRecord.service_date.asc(), DailyRecord.item_id.asc()).all()

    if not rows:
        return {
            "horizon_days": horizon_days,
            "records_evaluated": 0,
            "shortage_penalty_per_unit": shortage_penalty_per_unit,
            "waste_disposal_cost_per_unit": waste_disposal_cost_per_unit,
            "policies": [],
            "item_breakdown": [],
        }

    # Estimate per-item mean & std from uncensored historical demand to represent forecast baseline
    item_stats: Dict[int, Dict[str, float]] = {}
    by_item_sales: Dict[int, List[float]] = {}
    for rec, item in rows:
        # For censored observations, treat latent demand conservatively as +12% above sold for simulation realism
        eff_demand = rec.units_sold * 1.12 if rec.is_censored else float(rec.units_sold)
        by_item_sales.setdefault(item.id, []).append(eff_demand)

    for iid, vals in by_item_sales.items():
        arr = np.array(vals, dtype=float)
        item_stats[iid] = {
            "mean": float(np.mean(arr)),
            "std": max(4.0, float(np.std(arr)) if len(arr) > 1 else 6.0),
        }

    policy_configs = [
        ("Conservative", cons_level, False),
        ("Balanced", bal_default, True),  # True => responds directly to Newsvendor critical ratio
        ("High-Demand", high_level, False),
    ]

    policies_out = []
    item_breakdown_map: Dict[int, Dict[str, Any]] = {}

    for policy_name, base_level, use_newsvendor_cr in policy_configs:
        total_prepared = 0
        total_sold = 0
        total_leftover = 0
        total_shortage = 0
        stock_out_events = 0
        total_waste_cost = 0.0
        total_lost_sales_cost = 0.0

        for rec, item in rows:
            stats = item_stats[item.id]
            mu = stats["mean"]
            sigma = stats["std"]
            # Realized demand proxy (accounting for censored observations)
            realized_demand = int(round(rec.units_sold * 1.12)) if rec.is_censored else rec.units_sold

            c_overage = float(item.preparation_cost) + waste_disposal_cost_per_unit
            unit_margin = max(1.0, float(item.selling_price) - float(item.preparation_cost))
            c_underage = unit_margin + shortage_penalty_per_unit
            cr = c_underage / (c_underage + c_overage)

            if use_newsvendor_cr:
                fractile = max(0.20, min(0.95, cr))
            elif policy_name == "Conservative":
                fractile = min(base_level, cr)
            else:
                fractile = max(base_level, min(0.96, cr + 0.12))

            if item.perishability == "High" and item.shelf_life_hours <= 4.0:
                fractile = min(fractile, 0.88)

            prep_qty = int(round(mu + norm.ppf(fractile) * sigma))
            prep_qty = max(item.min_prep_qty, min(item.max_prep_capacity, prep_qty))

            sold = min(prep_qty, realized_demand)
            leftover = max(0, prep_qty - realized_demand)
            shortage = max(0, realized_demand - prep_qty)

            if shortage > 0:
                stock_out_events += 1

            waste_cost = leftover * c_overage
            lost_cost = shortage * c_underage

            total_prepared += prep_qty
            total_sold += sold
            total_leftover += leftover
            total_shortage += shortage
            total_waste_cost += waste_cost
            total_lost_sales_cost += lost_cost

            if policy_name == "Balanced":
                entry = item_breakdown_map.setdefault(
                    item.id,
                    {
                        "item_id": item.id,
                        "item_code": item.item_code,
                        "item_name": item.name,
                        "prepared": 0,
                        "sold": 0,
                        "leftover": 0,
                        "shortage": 0,
                        "waste_cost": 0.0,
                        "lost_sales_cost": 0.0,
                    },
                )
                entry["prepared"] += prep_qty
                entry["sold"] += sold
                entry["leftover"] += leftover
                entry["shortage"] += shortage
                entry["waste_cost"] = round(entry["waste_cost"] + waste_cost, 2)
                entry["lost_sales_cost"] = round(entry["lost_sales_cost"] + lost_cost, 2)

        n_obs = len(rows)
        so_freq = round(stock_out_events / n_obs * 100.0, 2) if n_obs > 0 else 0.0
        total_expected_cost = round(total_waste_cost + total_lost_sales_cost, 2)
        avg_fractile = round(
            float(
                np.mean(
                    [
                        (
                            max(0.20, min(0.95, (max(1.0, it.selling_price - it.preparation_cost) + shortage_penalty_per_unit) / (max(1.0, it.selling_price - it.preparation_cost) + shortage_penalty_per_unit + it.preparation_cost + waste_disposal_cost_per_unit)))
                            if use_newsvendor_cr
                            else base_level
                        )
                        for _, it in rows[:8]
                    ]
                )
            ),
            2,
        )

        policy_dict = {
            "policy_name": policy_name,
            "service_level_target": avg_fractile,
            "shortage_penalty_per_unit": shortage_penalty_per_unit,
            "total_prepared": total_prepared,
            "total_sold": total_sold,
            "total_leftover": total_leftover,
            "total_shortage_units": total_shortage,
            "stock_out_events": stock_out_events,
            "stock_out_frequency_pct": so_freq,
            "estimated_waste_cost": round(total_waste_cost, 2),
            "estimated_lost_sales_cost": round(total_lost_sales_cost, 2),
            "total_expected_cost": total_expected_cost,
            "horizon_days": horizon_days,
            "is_historical_backtest": True,
            "assumptions_note": (
                f"Simulated over {horizon_days}-day historical window ({n_obs} item-slot records). "
                f"Shortage penalty=Rs.{shortage_penalty_per_unit}/unit + unit margin; Disposal cost=Rs.{waste_disposal_cost_per_unit}/unit + prep cost. "
                "Hypothetical policy counterfactual (not raw historical prep)."
            ),
        }
        policies_out.append(policy_dict)

        if save_results:
            db.add(
                SimulationResult(
                    organization_id=organization_id,
                    run_label=f"Sim-{horizon_days}d-Penalty{int(shortage_penalty_per_unit)}",
                    policy_name=policy_name,
                    shortage_penalty_per_unit=shortage_penalty_per_unit,
                    total_prepared=total_prepared,
                    total_sold=total_sold,
                    total_leftover=total_leftover,
                    stock_out_events=stock_out_events,
                    stock_out_frequency_pct=so_freq,
                    estimated_waste_cost=round(total_waste_cost, 2),
                    estimated_lost_sales_cost=round(total_lost_sales_cost, 2),
                    total_expected_cost=total_expected_cost,
                    horizon_days=horizon_days,
                    is_historical_backtest=True,
                )
            )

    if save_results:
        db.commit()

    return {
        "horizon_days": horizon_days,
        "records_evaluated": len(rows),
        "shortage_penalty_per_unit": shortage_penalty_per_unit,
        "waste_disposal_cost_per_unit": waste_disposal_cost_per_unit,
        "policies": policies_out,
        "item_breakdown": list(item_breakdown_map.values()),
    }


def run_penalty_sensitivity_curve(
    db: Session,
    waste_disposal_cost_per_unit: float = 3.0,
    eval_penalty_per_unit: float = 25.0,
    horizon_days: int = 30,
    organization_id: int = 1,
) -> Dict[str, Any]:
    """
    Evaluate Balanced policy quantities across candidate shortage penalties [0..100]
    under the SAME fixed evaluation cost matrix (`eval_penalty_per_unit`).
    """
    penalties = [0, 10, 20, 25, 40, 60, 80, 100]
    curve = []
    for p in penalties:
        sim = run_three_policy_simulation(
            db=db,
            shortage_penalty_per_unit=float(p),
            waste_disposal_cost_per_unit=waste_disposal_cost_per_unit,
            horizon_days=horizon_days,
            save_results=False,
            organization_id=organization_id,
        )
        bal = next((x for x in sim["policies"] if x["policy_name"] == "Balanced"), None)
        if bal:
            # Re-evaluate waste & lost sales under the SAME fixed evaluation penalty (like-for-like)
            eval_lost = round(bal["total_shortage_units"] * (eval_penalty_per_unit + 40.0), 2)
            eval_total = round(bal["estimated_waste_cost"] + eval_lost, 2)
            curve.append(
                {
                    "decision_penalty": p,
                    "total_prepared": bal["total_prepared"],
                    "total_leftover": bal["total_leftover"],
                    "total_shortage_units": bal["total_shortage_units"],
                    "estimated_waste_cost": bal["estimated_waste_cost"],
                    "like_for_like_lost_sales_cost": eval_lost,
                    "like_for_like_total_cost": eval_total,
                    "stock_out_frequency_pct": bal["stock_out_frequency_pct"],
                }
            )

    items = (
        db.query(FoodItem)
        .filter(FoodItem.organization_id == organization_id, FoodItem.is_active == True)
        .order_by(FoodItem.id.asc())
        .all()
    )
    break_even = [
        {
            "item_code": it.item_code,
            "item_name": it.name,
            "selling_price": it.selling_price,
            "preparation_cost": it.preparation_cost,
            "break_even_penalty_72pct": compute_break_even_penalty(it, waste_disposal_cost_per_unit, 0.72),
        }
        for it in items
    ]
    return {
        "eval_penalty_per_unit": eval_penalty_per_unit,
        "waste_disposal_cost_per_unit": waste_disposal_cost_per_unit,
        "horizon_days": horizon_days,
        "curve": curve,
        "break_even_penalties": break_even,
    }
