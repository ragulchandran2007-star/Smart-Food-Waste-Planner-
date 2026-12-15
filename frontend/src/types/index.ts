export interface AuthUser {
  username: string;
  email?: string | null;
  full_name?: string | null;
  role: "manager" | "viewer";
  organization_id?: number;
  can_manage?: boolean;
  auth_provider?: string;
  email_verified?: boolean;
  is_active?: boolean;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  username: string;
  email?: string | null;
  full_name?: string | null;
  role: "manager" | "viewer";
  organization_id?: number;
  can_manage?: boolean;
  auth_provider?: string;
}

export interface OtpRequestResponse {
  status: string;
  email: string;
  expires_in_seconds: number;
  message: string;
}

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

export interface PaginatedDailyRecords {
  total: number;
  page: number;
  page_size: number;
  items: DailyRecord[];
}

export interface CsvPreviewResponse {
  filename: string;
  headers: string[];
  total_rows: number;
  valid_rows: number;
  error_rows: number;
  duplicate_rows: number;
  mismatch_rows: number;
  errors: Array<{ row: number; error: string }>;
  preview: Array<Record<string, unknown>>;
}

export interface CsvCommitResponse {
  job_id: number;
  filename: string;
  inserted_rows: number;
  skipped_duplicates: number;
  flagged_mismatches: number;
  error_rows: number;
  status: string;
}

export interface CanteenEvent {
  id: number;
  title: string;
  event_date: string;
  event_type: "Campus Event" | "Exam" | "Holiday" | "Closure" | "Special";
  status: "Planned" | "Cancelled" | "Completed";
  expected_impact_pct: number;
  impact_basis: string;
  affected_meal_slots: string;
  description: string | null;
}

export interface DataHonestyStatus {
  real_history_days: number;
  sample_history_days: number;
  real_history_rows: number;
  min_real_history_days: number;
  has_sufficient_real_history: boolean;
  accuracy_source_label: "real_sales" | "sample_data";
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

export interface CensoringComparisonRow {
  strategy: string;
  censored_rows_eval: number;
  censored_mae_vs_true: number;
  censored_rmse_vs_true: number;
  censored_bias_vs_true: number;
  holdout_true_mae: number;
  holdout_true_bias: number;
}

export interface MentorHoldoutResult {
  model_version: string;
  model_name: string;
  rows_scored: number;
  metrics: { mae: number; rmse: number; wape: number; mape: number | null; bias: number };
  plot_path: string;
  predictions: Array<{
    service_date: string;
    item_code: string;
    item_name: string;
    actual: number;
    is_lower_bound_censored: boolean;
    predicted: number;
    lower_bound: number;
    upper_bound: number;
    error: number;
  }>;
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
  is_accepted?: boolean;
  expected_leftover: number;
  expected_shortage: number;
  expected_waste_cost: number;
  expected_lost_sales_cost: number;
  expected_total_cost: number;
  explanation: string;
  censoring_warning: boolean;
  censoring_note: string | null;
}

export interface ManagerOverrideRecord {
  id: number;
  preparation_plan_id: number;
  item_id: number;
  item_name: string;
  plan_date: string;
  original_recommended_qty: number;
  final_qty: number;
  reason: string;
  manager_name: string;
  created_at: string;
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

export interface SimulationResponse {
  horizon_days: number;
  records_evaluated: number;
  shortage_penalty_per_unit: number;
  waste_disposal_cost_per_unit: number;
  policies: PolicySimulation[];
  item_breakdown: Array<Record<string, unknown>>;
}

export interface SensitivityCurveResponse {
  eval_penalty_per_unit: number;
  waste_disposal_cost_per_unit: number;
  horizon_days: number;
  curve: Array<{
    decision_penalty: number;
    total_prepared: number;
    total_leftover: number;
    total_shortage_units: number;
    estimated_waste_cost: number;
    like_for_like_lost_sales_cost: number;
    like_for_like_total_cost: number;
    stock_out_frequency_pct: number;
  }>;
  break_even_penalties: Array<{
    item_code: string;
    item_name: string;
    selling_price: number;
    preparation_cost: number;
    break_even_penalty_72pct: number;
  }>;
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

export interface DashboardSummary {
  has_data: boolean;
  date_window: { start: string; end: string; range_key: string } | null;
  kpis: {
    total_food_items: number;
    active_food_items?: number;
    total_units_prepared: number;
    total_units_sold: number;
    total_leftover_units: number;
    food_waste_cost: number;
    estimated_lost_sales_cost: number;
    stock_out_count: number;
    reconciliation_mismatch_count: number;
  };
  daily_trend: Array<{ date: string; prepared: number; sold: number; leftover: number; waste_cost: number }>;
  popular_items: Array<{ item_id: number; item_code: string; item_name: string; meal_slot: string; sold: number; stock_out_days: number }>;
  highest_wastage_items: Array<{ item_id: number; item_code: string; item_name: string; leftover: number; waste_cost: number }>;
  stock_out_alerts: Array<{ service_date: string; item_code: string; item_name: string; meal_slot: string; units_sold: number; stock_out_time: string }>;
  upcoming_events: Array<{ id: number; title: string; event_date: string; event_type: string; status: string; expected_impact_pct: number }>;
  today_recommendations: Array<{ id: number; plan_date: string; item_name: string; meal_slot: string; predicted_demand: number; recommended_qty: number; final_qty: number; is_overridden: boolean }>;
  recent_activities: Array<{ id: number; action: string; entity_type: string; details: string; actor: string; created_at: string }>;
}

export interface EdaReport {
  total_records: number;
  unique_days: number;
  date_range: { start: string; end: string } | null;
  missing_values: Record<string, number>;
  duplicate_count: number;
  reconciliation_summary: { matched: number; mismatch: number };
  censoring_summary: {
    censored_count: number;
    censored_pct: number;
    by_item: Array<{ item_code: string; item_name: string; total_days: number; censored_days: number; censored_pct: number }>;
  };
  provenance_breakdown: Array<{ data_source: string; record_count: number; unique_days: number }>;
  outliers: Array<{ service_date: string; item_code: string; item_name: string; units_sold: number; day_type: string; reason: string }>;
  meal_slot_analysis: Array<{ meal_slot: string; avg_prepared: number; avg_sold: number; avg_leftover: number; stock_outs: number }>;
  dow_analysis: Array<{ dow_num: number; dow_name: string; avg_sold: number; avg_prepared: number; avg_leftover: number }>;
  event_comparison: Array<{ label: string; record_count: number; avg_sold: number; avg_leftover: number; stock_out_rate: number }>;
  item_summary: Array<Record<string, unknown>>;
  leakage_checks: Array<{ check: string; status: string; detail: string }>;
}

export interface ReportTableResponse {
  report_type: string;
  title: string;
  subtitle: string;
  headers: string[];
  rows: Array<Array<string | number | boolean>>;
  row_count: number;
}
