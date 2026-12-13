export interface FoodItem {
  id: number;
  item_code: string;
  name: string;
  category: string;
  meal_slot: "Breakfast" | "Lunch" | "Snacks" | "Dinner";
  selling_price: number;
  preparation_cost: number;
  price_band: "Budget" | "Standard" | "Premium";
  shelf_life_hours: number;
  perishability: "High" | "Medium" | "Low";
  min_prep_qty: number;
  max_prep_capacity: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface DailyRecord {
  id: number;
  service_date: string;
  meal_slot: string;
  item_id: number;
  item_name: string;
  item_code: string;
  units_prepared: number;
  units_sold: number;
  leftover_units: number;
  other_disposal_units: number;
  reconciliation_status: "matched" | "mismatch";
  reconciliation_diff: number;
  stock_out_flag: boolean;
  stock_out_time: string | null;
  is_censored: boolean;
  price_band: string;
  event_flag: boolean;
  day_type: string;
  is_closure_day: boolean;
  data_source: string;
  notes: string | null;
}

export interface CanteenEvent {
  id: number;
  title: string;
  event_date: string;
  event_type: "Campus Event" | "Exam" | "Holiday" | "Closure" | "Special";
  status: "Planned" | "Cancelled" | "Completed";
  expected_impact_pct: number;
  impact_basis: string;
  description: string | null;
}

export interface ModelMetric {
  id: number;
  candidate_name: string;
  split_name: "validation" | "holdout";
  mae: number;
  rmse: number;
  wape: number;
  mape: number | null;
  bias: number;
  interval_coverage: number | null;
  is_selected: boolean;
  per_item_metrics_json: string | null;
}

export interface ModelVersion {
  id: number;
  version_tag: string;
  model_name: string;
  is_active: boolean;
  status: string;
  artifact_path: string;
  training_rows: number;
  validation_rows: number;
  holdout_rows: number;
  feature_count: number;
  training_duration_sec: number;
  censoring_strategy: string;
  hyperparameters_json: string;
  training_log: string;
  trained_at: string;
  metrics: ModelMetric[];
}

export interface PredictionItem {
  id: number;
  model_version_id: number;
  target_date: string;
  meal_slot: string;
  item_id: number;
  item_name: string;
  item_code: string;
  predicted_demand: number;
  lower_bound: number;
  upper_bound: number;
  uncertainty_method: string;
  censoring_warning: boolean;
  censoring_note: string | null;
  event_flag_used: boolean;
}

export interface PreparationPlan {
  id: number;
  plan_date: string;
  meal_slot: string;
  item_id: number;
  item_name: string;
  item_code: string;
  perishability: string;
  shelf_life_hours: number;
  max_prep_capacity: number;
  policy_name: string;
  shortage_penalty_used: number;
  predicted_demand: number;
  lower_bound: number;
  upper_bound: number;
  recommended_qty: number;
  final_qty: number;
  is_overridden: boolean;
  expected_leftover: number;
  expected_shortage: number;
  expected_waste_cost: number;
  expected_lost_sales_cost: number;
  expected_total_cost: number;
  explanation: string;
  censoring_warning: boolean;
  censoring_note: string | null;
}

export interface PolicySimulation {
  policy_name: string;
  service_level_target: number;
  shortage_penalty_per_unit: number;
  total_prepared: number;
  total_sold: number;
  total_leftover: number;
  total_shortage_units: number;
  stock_out_events: number;
  stock_out_frequency_pct: number;
  estimated_waste_cost: number;
  estimated_lost_sales_cost: number;
  total_expected_cost: number;
  horizon_days: number;
  is_historical_backtest: boolean;
  assumptions_note: string;
}

export interface CostAssumption {
  id: number;
  name: string;
  shortage_penalty_per_unit: number;
  waste_disposal_cost_per_unit: number;
  conservative_service_level: number;
  balanced_service_level: number;
  high_demand_service_level: number;
  time_horizon_days: number;
}
