from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(160), nullable=False)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    username = Column(String(64), unique=True, index=True, nullable=False)
    email = Column(String(160), unique=True, index=True, nullable=True)
    full_name = Column(String(120), nullable=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="viewer")  # manager, viewer
    auth_provider = Column(String(32), nullable=False, default="local")  # local, google, otp
    email_verified = Column(Boolean, nullable=False, default=False)
    is_active = Column(Boolean, nullable=False, default=True)
    token_valid_after = Column(DateTime, nullable=True)
    otp_verified_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    jti = Column(String(128), unique=True, index=True, nullable=False)
    token_type = Column(String(16), nullable=False, default="access")
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, default=utcnow, nullable=False)


class StaffInvite(Base):
    __tablename__ = "staff_invites"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    email = Column(String(160), index=True, nullable=False)
    role = Column(String(32), nullable=False, default="viewer")
    token_hash = Column(String(128), unique=True, index=True, nullable=False)
    invited_by = Column(String(160), nullable=False)
    used = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class OtpCode(Base):
    __tablename__ = "otp_codes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(160), index=True, nullable=False)
    code_hash = Column(String(128), nullable=False)
    purpose = Column(String(32), nullable=False, default="login")  # login, register, reset_password
    attempts = Column(Integer, nullable=False, default=0)
    used = Column(Boolean, nullable=False, default=False)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class RateLimitHit(Base):
    __tablename__ = "rate_limit_hits"

    id = Column(Integer, primary_key=True, autoincrement=True)
    bucket_key = Column(String(192), index=True, nullable=False)
    hit_at = Column(Float, nullable=False)
    locked_until = Column(Float, nullable=True)


class TrainingJob(Base):
    __tablename__ = "training_jobs"

    id = Column(String(64), primary_key=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    censoring_strategy = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="queued")  # queued, running, completed, failed
    model_version_id = Column(Integer, ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, default=utcnow, nullable=False)
    finished_at = Column(DateTime, nullable=True)


class FoodItem(Base):
    __tablename__ = "food_items"
    __table_args__ = (
        UniqueConstraint("organization_id", "item_code", name="uq_food_items_org_code"),
        UniqueConstraint("organization_id", "name", name="uq_food_items_org_name"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    item_code = Column(String(32), index=True, nullable=False)
    name = Column(String(120), nullable=False)
    category = Column(String(64), nullable=False)
    meal_slot = Column(String(32), nullable=False)
    selling_price = Column(Float, nullable=False)
    preparation_cost = Column(Float, nullable=False)
    price_band = Column(String(32), nullable=False, default="Standard")
    shelf_life_hours = Column(Float, nullable=False)
    perishability = Column(String(32), nullable=False)  # High, Medium, Low
    min_prep_qty = Column(Integer, nullable=False, default=5)
    max_prep_capacity = Column(Integer, nullable=False, default=250)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    daily_records = relationship("DailyRecord", back_populates="food_item")
    predictions = relationship("Prediction", back_populates="food_item")
    preparation_plans = relationship("PreparationPlan", back_populates="food_item")


class DailyRecord(Base):
    __tablename__ = "daily_records"
    __table_args__ = (
        UniqueConstraint("organization_id", "service_date", "meal_slot", "item_id", name="uq_daily_org_date_slot_item"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    service_date = Column(Date, index=True, nullable=False)
    meal_slot = Column(String(32), index=True, nullable=False)
    item_id = Column(Integer, ForeignKey("food_items.id", ondelete="CASCADE"), index=True, nullable=False)
    units_prepared = Column(Integer, nullable=False)
    units_sold = Column(Integer, nullable=False)
    leftover_units = Column(Integer, nullable=False)
    other_disposal_units = Column(Integer, nullable=False, default=0)
    reconciliation_status = Column(String(32), nullable=False, default="matched")
    reconciliation_diff = Column(Integer, nullable=False, default=0)
    stock_out_flag = Column(Boolean, nullable=False, default=False)
    stock_out_time = Column(String(16), nullable=True)
    is_censored = Column(Boolean, nullable=False, default=False)
    price_band = Column(String(32), nullable=False, default="Standard")
    event_flag = Column(Boolean, nullable=False, default=False)
    day_type = Column(String(32), nullable=False, default="Weekday")
    is_closure_day = Column(Boolean, nullable=False, default=False)
    data_source = Column(String(32), nullable=False, default="synthetic")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    food_item = relationship("FoodItem", back_populates="daily_records")


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    title = Column(String(150), nullable=False)
    event_date = Column(Date, index=True, nullable=False)
    event_type = Column(String(32), nullable=False)  # Campus Event, Exam, Holiday, Closure, Special
    status = Column(String(32), nullable=False, default="Planned")  # Planned, Cancelled, Completed
    expected_impact_pct = Column(Float, nullable=False, default=0.0)
    impact_basis = Column(String(120), nullable=False, default="Historical observation")
    affected_meal_slots = Column(String(64), nullable=False, default="All")
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    version_tag = Column(String(64), unique=True, nullable=False)
    model_name = Column(String(64), nullable=False)
    is_active = Column(Boolean, nullable=False, default=False)
    status = Column(String(32), nullable=False, default="Trained")
    artifact_path = Column(String(255), nullable=False)
    training_rows = Column(Integer, nullable=False)
    validation_rows = Column(Integer, nullable=False)
    holdout_rows = Column(Integer, nullable=False)
    feature_count = Column(Integer, nullable=False)
    training_duration_sec = Column(Float, nullable=False)
    censoring_strategy = Column(String(160), nullable=False)
    hyperparameters_json = Column(Text, nullable=False)
    training_log = Column(Text, nullable=False)
    trained_at = Column(DateTime, default=utcnow, nullable=False)

    metrics = relationship("ModelMetric", back_populates="model_version", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="model_version")


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    model_version_id = Column(Integer, ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False)
    candidate_name = Column(String(64), nullable=False)
    split_name = Column(String(32), nullable=False)  # validation, holdout
    mae = Column(Float, nullable=False)
    rmse = Column(Float, nullable=False)
    wape = Column(Float, nullable=False)
    mape = Column(Float, nullable=True)
    bias = Column(Float, nullable=False)
    interval_coverage = Column(Float, nullable=True)
    is_selected = Column(Boolean, nullable=False, default=False)
    per_item_metrics_json = Column(Text, nullable=True)

    model_version = relationship("ModelVersion", back_populates="metrics")


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    model_version_id = Column(Integer, ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False)
    target_date = Column(Date, index=True, nullable=False)
    meal_slot = Column(String(32), nullable=False)
    item_id = Column(Integer, ForeignKey("food_items.id", ondelete="CASCADE"), index=True, nullable=False)
    predicted_demand = Column(Float, nullable=False)
    lower_bound = Column(Float, nullable=False)
    upper_bound = Column(Float, nullable=False)
    uncertainty_method = Column(String(80), nullable=False)
    censoring_warning = Column(Boolean, nullable=False, default=False)
    censoring_note = Column(String(255), nullable=True)
    event_flag_used = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    model_version = relationship("ModelVersion", back_populates="predictions")
    food_item = relationship("FoodItem", back_populates="predictions")


class PreparationPlan(Base):
    __tablename__ = "preparation_plans"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    plan_date = Column(Date, index=True, nullable=False)
    meal_slot = Column(String(32), nullable=False)
    item_id = Column(Integer, ForeignKey("food_items.id", ondelete="CASCADE"), index=True, nullable=False)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="SET NULL"), nullable=True)
    policy_name = Column(String(32), nullable=False, default="Balanced")
    shortage_penalty_used = Column(Float, nullable=False)
    predicted_demand = Column(Float, nullable=False)
    lower_bound = Column(Float, nullable=False)
    upper_bound = Column(Float, nullable=False)
    recommended_qty = Column(Integer, nullable=False)
    final_qty = Column(Integer, nullable=False)
    is_overridden = Column(Boolean, nullable=False, default=False)
    is_accepted = Column(Boolean, nullable=False, default=False)
    expected_leftover = Column(Float, nullable=False)
    expected_shortage = Column(Float, nullable=False)
    expected_waste_cost = Column(Float, nullable=False)
    expected_lost_sales_cost = Column(Float, nullable=False)
    expected_total_cost = Column(Float, nullable=False)
    explanation = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    food_item = relationship("FoodItem", back_populates="preparation_plans")
    overrides = relationship("ManagerOverride", back_populates="preparation_plan", cascade="all, delete-orphan")


class ManagerOverride(Base):
    __tablename__ = "manager_overrides"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    preparation_plan_id = Column(Integer, ForeignKey("preparation_plans.id", ondelete="CASCADE"), nullable=False)
    item_id = Column(Integer, ForeignKey("food_items.id", ondelete="CASCADE"), nullable=False)
    plan_date = Column(Date, nullable=False)
    original_recommended_qty = Column(Integer, nullable=False)
    final_qty = Column(Integer, nullable=False)
    reason = Column(String(255), nullable=False)
    manager_name = Column(String(64), nullable=False, default="Canteen Manager")
    created_at = Column(DateTime, default=utcnow, nullable=False)

    preparation_plan = relationship("PreparationPlan", back_populates="overrides")


class CostAssumption(Base):
    __tablename__ = "cost_assumptions"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="uq_cost_assumptions_org_name"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    name = Column(String(64), nullable=False)
    shortage_penalty_per_unit = Column(Float, nullable=False, default=25.0)
    waste_disposal_cost_per_unit = Column(Float, nullable=False, default=3.0)
    conservative_service_level = Column(Float, nullable=False, default=0.50)
    balanced_service_level = Column(Float, nullable=False, default=0.72)
    high_demand_service_level = Column(Float, nullable=False, default=0.90)
    time_horizon_days = Column(Integer, nullable=False, default=30)
    is_active = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class SimulationResult(Base):
    __tablename__ = "simulation_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    run_label = Column(String(120), nullable=False)
    policy_name = Column(String(32), nullable=False)
    shortage_penalty_per_unit = Column(Float, nullable=False)
    total_prepared = Column(Integer, nullable=False)
    total_sold = Column(Integer, nullable=False)
    total_leftover = Column(Integer, nullable=False)
    stock_out_events = Column(Integer, nullable=False)
    stock_out_frequency_pct = Column(Float, nullable=False)
    estimated_waste_cost = Column(Float, nullable=False)
    estimated_lost_sales_cost = Column(Float, nullable=False)
    total_expected_cost = Column(Float, nullable=False)
    horizon_days = Column(Integer, nullable=False)
    is_historical_backtest = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    action = Column(String(64), nullable=False)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=True)
    details = Column(Text, nullable=False)
    actor = Column(String(64), nullable=False, default="Canteen Manager")
    created_at = Column(DateTime, default=utcnow, nullable=False)


class DataImportJob(Base):
    __tablename__ = "data_import_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), index=True, nullable=False, default=1)
    filename = Column(String(255), nullable=False)
    total_rows = Column(Integer, nullable=False)
    inserted_rows = Column(Integer, nullable=False)
    skipped_duplicates = Column(Integer, nullable=False)
    flagged_mismatches = Column(Integer, nullable=False)
    error_rows = Column(Integer, nullable=False)
    cleaning_log_json = Column(Text, nullable=False)
    status = Column(String(32), nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
