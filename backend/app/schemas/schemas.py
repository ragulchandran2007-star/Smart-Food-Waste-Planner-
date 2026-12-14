from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


# --- Food Items ---
class FoodItemBase(BaseModel):
    item_code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=64)
    meal_slot: str = Field(..., pattern="^(Breakfast|Lunch|Snacks|Dinner)$")
    selling_price: float = Field(..., gt=0)
    preparation_cost: float = Field(..., gt=0)
    price_band: str = Field(default="Standard", pattern="^(Budget|Standard|Premium)$")
    shelf_life_hours: float = Field(..., gt=0, le=72)
    perishability: str = Field(..., pattern="^(High|Medium|Low)$")
    min_prep_qty: int = Field(default=5, ge=0)
    max_prep_capacity: int = Field(..., gt=0)
    is_active: bool = True

    @model_validator(mode="after")
    def check_bounds_and_margin(self):
        if self.min_prep_qty > self.max_prep_capacity:
            raise ValueError("min_prep_qty cannot exceed max_prep_capacity")
        if self.preparation_cost >= self.selling_price:
            raise ValueError("preparation_cost must be less than selling_price")
        return self


class FoodItemCreate(FoodItemBase):
    pass


class FoodItemUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    category: Optional[str] = None
    meal_slot: Optional[str] = Field(None, pattern="^(Breakfast|Lunch|Snacks|Dinner)$")
    selling_price: Optional[float] = Field(None, gt=0)
    preparation_cost: Optional[float] = Field(None, gt=0)
    price_band: Optional[str] = Field(None, pattern="^(Budget|Standard|Premium)$")
    shelf_life_hours: Optional[float] = Field(None, gt=0, le=72)
    perishability: Optional[str] = Field(None, pattern="^(High|Medium|Low)$")
    min_prep_qty: Optional[int] = Field(None, ge=0)
    max_prep_capacity: Optional[int] = Field(None, gt=0)
    is_active: Optional[bool] = None


class FoodItemOut(FoodItemBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Daily Records ---
class DailyRecordBase(BaseModel):
    service_date: date
    meal_slot: str = Field(..., pattern="^(Breakfast|Lunch|Snacks|Dinner)$")
    item_id: int
    units_prepared: int = Field(..., ge=0)
    units_sold: int = Field(..., ge=0)
    leftover_units: int = Field(..., ge=0)
    other_disposal_units: int = Field(default=0, ge=0)
    stock_out_flag: bool = False
    stock_out_time: Optional[str] = None
    price_band: str = Field(default="Standard", pattern="^(Budget|Standard|Premium)$")
    event_flag: bool = False
    day_type: str = Field(default="Weekday")
    is_closure_day: bool = False
    data_source: str = Field(default="manual_log")
    notes: Optional[str] = None


class DailyRecordCreate(DailyRecordBase):
    pass


class DailyRecordUpdate(BaseModel):
    units_prepared: Optional[int] = Field(None, ge=0)
    units_sold: Optional[int] = Field(None, ge=0)
    leftover_units: Optional[int] = Field(None, ge=0)
    other_disposal_units: Optional[int] = Field(None, ge=0)
    stock_out_flag: Optional[bool] = None
    stock_out_time: Optional[str] = None
    event_flag: Optional[bool] = None
    day_type: Optional[str] = None
    is_closure_day: Optional[bool] = None
    notes: Optional[str] = None


class DailyRecordOut(DailyRecordBase):
    id: int
    item_name: Optional[str] = None
    item_code: Optional[str] = None
    reconciliation_status: str
    reconciliation_diff: int
    is_censored: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Events ---
class EventBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=150)
    event_date: date
    event_type: str = Field(..., pattern="^(Campus Event|Exam|Holiday|Closure|Special)$")
    status: str = Field(default="Planned", pattern="^(Planned|Cancelled|Completed)$")
    expected_impact_pct: float = Field(default=0.0, ge=-100.0, le=200.0)
    impact_basis: str = Field(default="Historical observation", max_length=120)
    affected_meal_slots: str = Field(default="All", max_length=64)
    description: Optional[str] = None


class EventCreate(EventBase):
    pass


class EventUpdate(BaseModel):
    title: Optional[str] = None
    event_date: Optional[date] = None
    event_type: Optional[str] = Field(None, pattern="^(Campus Event|Exam|Holiday|Closure|Special)$")
    status: Optional[str] = Field(None, pattern="^(Planned|Cancelled|Completed)$")
    expected_impact_pct: Optional[float] = Field(None, ge=-100.0, le=200.0)
    impact_basis: Optional[str] = None
    affected_meal_slots: Optional[str] = None
    description: Optional[str] = None


class EventOut(EventBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- ML Training & Predictions ---
class TrainModelRequest(BaseModel):
    censoring_strategy: str = Field(
        default="em_censored_imputation",
        description="How stock-out censored records are handled during demand training (naive, exclude_censored, em_censored_imputation).",
    )
    force_retrain: bool = False


class ModelMetricOut(BaseModel):
    id: int
    candidate_name: str
    split_name: str
    mae: float
    rmse: float
    wape: float
    mape: Optional[float]
    bias: float
    interval_coverage: Optional[float]
    is_selected: bool
    per_item_metrics_json: Optional[str] = None

    model_config = {"from_attributes": True}


class ModelVersionOut(BaseModel):
    id: int
    version_tag: str
    model_name: str
    is_active: bool
    status: str
    artifact_path: str
    training_rows: int
    validation_rows: int
    holdout_rows: int
    feature_count: int
    training_duration_sec: float
    censoring_strategy: str
    hyperparameters_json: str
    training_log: str
    trained_at: datetime
    metrics: List[ModelMetricOut] = []

    model_config = {"from_attributes": True}


class ForecastRequest(BaseModel):
    target_date: date
    meal_slot: Optional[str] = None
    item_ids: Optional[List[int]] = None


class PredictionOut(BaseModel):
    id: int
    model_version_id: int
    target_date: date
    meal_slot: str
    item_id: int
    item_name: Optional[str] = None
    item_code: Optional[str] = None
    predicted_demand: float
    lower_bound: float
    upper_bound: float
    uncertainty_method: str
    censoring_warning: bool
    censoring_note: Optional[str] = None
    event_flag_used: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Preparation Planner & Overrides ---
class GeneratePlanRequest(BaseModel):
    plan_date: date
    meal_slot: Optional[str] = None
    policy_name: str = Field(default="Balanced", pattern="^(Conservative|Balanced|High-Demand)$")
    shortage_penalty_per_unit: Optional[float] = Field(None, ge=0)


class OverrideRequest(BaseModel):
    final_qty: int = Field(..., ge=0)
    reason: str = Field(..., min_length=3, max_length=255)
    manager_name: str = Field(default="Canteen Manager", max_length=64)


class PreparationPlanOut(BaseModel):
    id: int
    plan_date: date
    meal_slot: str
    item_id: int
    item_name: Optional[str] = None
    item_code: Optional[str] = None
    perishability: Optional[str] = None
    shelf_life_hours: Optional[float] = None
    max_prep_capacity: Optional[int] = None
    policy_name: str
    shortage_penalty_used: float
    predicted_demand: float
    lower_bound: float
    upper_bound: float
    recommended_qty: int
    final_qty: int
    is_overridden: bool
    is_accepted: bool = False
    expected_leftover: float
    expected_shortage: float
    expected_waste_cost: float
    expected_lost_sales_cost: float
    expected_total_cost: float
    explanation: str
    censoring_warning: bool = False
    censoring_note: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ManagerOverrideOut(BaseModel):
    id: int
    preparation_plan_id: int
    item_id: int
    item_name: Optional[str] = None
    plan_date: date
    original_recommended_qty: int
    final_qty: int
    reason: str
    manager_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Cost Simulator & Assumptions ---
class CostAssumptionUpdate(BaseModel):
    shortage_penalty_per_unit: Optional[float] = Field(None, ge=0)
    waste_disposal_cost_per_unit: Optional[float] = Field(None, ge=0)
    conservative_service_level: Optional[float] = Field(None, gt=0.05, lt=0.99)
    balanced_service_level: Optional[float] = Field(None, gt=0.05, lt=0.99)
    high_demand_service_level: Optional[float] = Field(None, gt=0.05, lt=0.99)
    time_horizon_days: Optional[int] = Field(None, ge=1, le=365)


class CostAssumptionOut(BaseModel):
    id: int
    name: str
    shortage_penalty_per_unit: float
    waste_disposal_cost_per_unit: float
    conservative_service_level: float
    balanced_service_level: float
    high_demand_service_level: float
    time_horizon_days: int
    is_active: bool
    updated_at: datetime

    model_config = {"from_attributes": True}


class SimulationRequest(BaseModel):
    shortage_penalty_per_unit: float = Field(default=25.0, ge=0, le=500)
    waste_disposal_cost_per_unit: float = Field(default=3.0, ge=0, le=100)
    horizon_days: int = Field(default=30, ge=7, le=90)
    item_id: Optional[int] = None
    save_results: bool = True


class PolicySimulationOut(BaseModel):
    policy_name: str
    service_level_target: float
    shortage_penalty_per_unit: float
    total_prepared: int
    total_sold: int
    total_leftover: int
    total_shortage_units: int
    stock_out_events: int
    stock_out_frequency_pct: float
    estimated_waste_cost: float
    estimated_lost_sales_cost: float
    total_expected_cost: float
    horizon_days: int
    is_historical_backtest: bool
    assumptions_note: str


class SimulationResponse(BaseModel):
    horizon_days: int
    records_evaluated: int
    shortage_penalty_per_unit: float
    waste_disposal_cost_per_unit: float
    policies: List[PolicySimulationOut]
    item_breakdown: List[Dict[str, Any]]
