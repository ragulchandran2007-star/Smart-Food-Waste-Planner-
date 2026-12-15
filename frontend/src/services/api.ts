import type {
  AuthUser,
  CanteenEvent,
  CensoringComparisonRow,
  CostAssumption,
  CsvCommitResponse,
  CsvPreviewResponse,
  DailyRecord,
  DashboardSummary,
  DataHonestyStatus,
  EdaReport,
  FoodItem,
  LoginResponse,
  ManagerOverrideRecord,
  MentorHoldoutResult,
  ModelVersion,
  OtpRequestResponse,
  PaginatedDailyRecords,
  PredictionItem,
  PreparationPlan,
  ReportTableResponse,
  SensitivityCurveResponse,
  SimulationResponse,
} from "../types";

const API_BASE = "/api/v1";
let inMemoryAccessToken: string | null = null;
let inflightRefresh: Promise<string | null> | null = null;
let inflightRefreshSession: Promise<LoginResponse> | null = null;

export function getAuthToken(): string | null {
  return inMemoryAccessToken;
}

export function setAuthToken(token: string | null): void {
  inMemoryAccessToken = token;
}

async function trySilentRefresh(): Promise<string | null> {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    try {
      const r = await fetch(`${API_BASE}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
      });
      if (!r.ok) return null;
      const data = (await r.json()) as LoginResponse;
      if (data?.access_token) {
        setAuthToken(data.access_token);
        return data.access_token;
      }
      return null;
    } catch {
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

export function getNextServiceDate(): string {
  const now = new Date();
  // If before 10 AM, plan for today; otherwise plan for tomorrow's service
  if (now.getHours() >= 10) {
    now.setDate(now.getDate() + 1);
  }
  const yyyy = now.getFullYear();
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  const dd = String(now.getDate()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd}`;
}

async function request<T>(path: string, options?: RequestInit, retried = false): Promise<T> {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    ...(options?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    ...options,
    headers: {
      ...headers,
      ...(options?.headers as Record<string, string> | undefined),
    },
  });

  if (res.status === 401 && !retried && !path.startsWith("/auth/")) {
    const newToken = await trySilentRefresh();
    if (newToken) {
      return request<T>(path, options, true);
    }
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.error?.message) {
        msg = String(err.error.message);
      } else if (Array.isArray(err?.detail)) {
        const parts = err.detail
          .map((d: { loc?: unknown[]; msg?: string }) => {
            const loc = Array.isArray(d.loc)
              ? d.loc.filter((p) => p !== "body").join(".")
              : "";
            const text = String(d.msg || "Invalid value").replace(/^Value error,\s*/i, "");
            return loc ? `${loc}: ${text}` : text;
          })
          .filter(Boolean);
        if (parts.length > 0) msg = parts.join("; ");
      } else if (err?.detail) {
        msg = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export async function downloadAuthenticatedFile(path: string, fallbackFilename: string, retried = false): Promise<void> {
  const token = getAuthToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    headers,
  });
  if (res.status === 401 && !retried) {
    const newToken = await trySilentRefresh();
    if (newToken) {
      return downloadAuthenticatedFile(path, fallbackFilename, true);
    }
  }
  if (!res.ok) {
    throw new Error(`Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const disp = res.headers.get("Content-Disposition") || "";
  const match = disp.match(/filename="?([^";]+)"?/i);
  const filename = match?.[1] || fallbackFilename;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  login: (username: string, password: string, remember_me = true) =>
    request<LoginResponse>("/auth/login", { method: "POST", body: JSON.stringify({ username, password, remember_me }) }),
  refresh: (): Promise<LoginResponse> => {
    if (inflightRefreshSession) return inflightRefreshSession;
    inflightRefreshSession = request<LoginResponse>("/auth/refresh", { method: "POST" }).finally(() => {
      inflightRefreshSession = null;
    });
    return inflightRefreshSession;
  },
  logoutServer: () => request<{ status: string }>("/auth/logout", { method: "POST" }),
  deleteAccount: () => request<{ status: string; message: string }>("/auth/me", { method: "DELETE" }),
  register: (body: { email: string; full_name: string; password: string; invite_token?: string }) =>
    request<{ status: string; email: string; role: string; message: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  createInvite: (email: string, role: "manager" | "viewer") =>
    request<{ status: string; email: string; role: string; invite_token: string; expires_in_hours: number }>(
      "/auth/invites",
      { method: "POST", body: JSON.stringify({ email, role }) }
    ),
  requestOtp: (email: string, purpose: "login" | "register" | "reset_password" = "login") =>
    request<OtpRequestResponse>("/auth/otp/request", { method: "POST", body: JSON.stringify({ email, purpose }) }),
  verifyOtp: (email: string, otp: string) =>
    request<LoginResponse>("/auth/otp/verify", { method: "POST", body: JSON.stringify({ email, otp }) }),
  setPassword: (new_password: string, current_password?: string) =>
    request<LoginResponse>("/auth/set-password", {
      method: "POST",
      body: JSON.stringify({ new_password, ...(current_password ? { current_password } : {}) }),
    }),
  googleSignIn: (body: { id_token?: string; demo_email?: string; demo_name?: string }) =>
    request<LoginResponse>("/auth/google", { method: "POST", body: JSON.stringify(body) }),
  getMe: () => request<AuthUser>("/auth/me"),
  loadSampleData: () =>
    request<{ status: string; already_populated?: boolean; message: string }>("/auth/load-sample-data", {
      method: "POST",
    }),
  resetDemoData: () => request<{ status: string; message: string }>("/auth/demo-reset", { method: "POST" }),

  getDashboard: (rangeKey: string, startDate?: string, endDate?: string) => {
    const params = new URLSearchParams({ range_key: rangeKey });
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    return request<DashboardSummary>(`/dashboard/summary?${params.toString()}`);
  },

  listFoodItems: (params?: { search?: string; meal_slot?: string; active_only?: boolean }) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.meal_slot) sp.set("meal_slot", params.meal_slot);
    if (params?.active_only) sp.set("active_only", "true");
    return request<FoodItem[]>(`/food-items?${sp.toString()}`);
  },
  createFoodItem: (body: Omit<FoodItem, "id" | "created_at" | "updated_at">) =>
    request<FoodItem>("/food-items", { method: "POST", body: JSON.stringify(body) }),
  updateFoodItem: (id: number, body: Partial<Omit<FoodItem, "id" | "item_code" | "created_at" | "updated_at">>) =>
    request<FoodItem>(`/food-items/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteFoodItem: (id: number, hardDelete = false) =>
    request<{ status: string }>(`/food-items/${id}${hardDelete ? "?hard_delete=true" : ""}`, { method: "DELETE" }),

  listDailyRecords: (params: Record<string, string>) => {
    const sp = new URLSearchParams(params);
    return request<PaginatedDailyRecords>(`/daily-records?${sp.toString()}`);
  },
  createDailyRecord: (body: Record<string, unknown>) =>
    request<DailyRecord>("/daily-records", { method: "POST", body: JSON.stringify(body) }),
  updateDailyRecord: (id: number, body: Record<string, unknown>) =>
    request<DailyRecord>(`/daily-records/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteDailyRecord: (id: number) =>
    request<{ status: string; id: number }>(`/daily-records/${id}`, { method: "DELETE" }),
  previewCsvImport: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<CsvPreviewResponse>("/daily-records/import/preview", { method: "POST", body: fd });
  },
  commitCsvImport: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<CsvCommitResponse>("/daily-records/import/commit", { method: "POST", body: fd });
  },

  listEvents: () => request<CanteenEvent[]>("/events"),
  createEvent: (body: Omit<CanteenEvent, "id">) =>
    request<CanteenEvent>("/events", { method: "POST", body: JSON.stringify(body) }),
  updateEvent: (id: number, body: Partial<CanteenEvent>) =>
    request<CanteenEvent>(`/events/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  cancelEvent: (id: number) => request<CanteenEvent>(`/events/${id}/cancel`, { method: "POST" }),
  deleteEvent: (id: number) =>
    request<{ status: string; id: number }>(`/events/${id}`, { method: "DELETE" }),

  trainModel: (censoringStrategy = "em_censored_imputation") =>
    request<ModelVersion>("/ml/train", { method: "POST", body: JSON.stringify({ censoring_strategy: censoringStrategy }) }),
  trainModelAsync: (censoringStrategy = "em_censored_imputation") =>
    request<{ job_id: string; status: string }>("/ml/train/async", {
      method: "POST",
      body: JSON.stringify({ censoring_strategy: censoringStrategy }),
    }),
  getTrainingJob: (jobId: string) =>
    request<{ job_id: string; status: string; error_message?: string | null }>(`/ml/train/jobs/${jobId}`),
  getActiveModel: () => request<ModelVersion | null>("/ml/models/active"),
  getModelHistory: () => request<ModelVersion[]>("/ml/models/history"),
  getCensoringComparison: () => request<CensoringComparisonRow[]>("/ml/censoring-comparison"),
  getDataHonestyStatus: () => request<DataHonestyStatus>("/ml/data-status"),
  scoreMentorHoldout: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<MentorHoldoutResult>("/ml/mentor-holdout", { method: "POST", body: fd });
  },
  generateForecast: (body: { target_date: string; meal_slot?: string }) =>
    request<PredictionItem[]>("/ml/forecast", { method: "POST", body: JSON.stringify(body) }),
  listForecasts: (targetDate?: string) =>
    request<PredictionItem[]>(`/ml/forecasts${targetDate ? `?target_date=${targetDate}` : ""}`),

  generatePlan: (body: { plan_date: string; meal_slot?: string; policy_name: string; shortage_penalty_per_unit?: number }) =>
    request<PreparationPlan[]>("/planner/generate", { method: "POST", body: JSON.stringify(body) }),
  listPlans: (planDate?: string) =>
    request<PreparationPlan[]>(`/planner/plans${planDate ? `?plan_date=${planDate}` : ""}`),
  overridePlan: (planId: number, body: { final_qty: number; reason: string; manager_name?: string }) =>
    request<PreparationPlan>(`/planner/plans/${planId}/override`, { method: "POST", body: JSON.stringify(body) }),
  acceptPlan: (planId: number) =>
    request<PreparationPlan>(`/planner/plans/${planId}/accept`, { method: "POST" }),
  listOverrides: () => request<ManagerOverrideRecord[]>("/planner/overrides"),

  getAssumptions: () => request<CostAssumption>("/planner/assumptions"),
  updateAssumptions: (body: Partial<CostAssumption>) =>
    request<CostAssumption>("/planner/assumptions", { method: "PUT", body: JSON.stringify(body) }),

  runSimulation: (body: { shortage_penalty_per_unit: number; waste_disposal_cost_per_unit: number; horizon_days: number }) =>
    request<SimulationResponse>("/simulator/run", { method: "POST", body: JSON.stringify(body) }),
  getSensitivityCurve: (evalPenalty = 25, disposalCost = 3, horizonDays = 30) =>
    request<SensitivityCurveResponse>(
      `/simulator/sensitivity?eval_penalty=${evalPenalty}&disposal_cost=${disposalCost}&horizon_days=${horizonDays}`
    ),

  getEdaReport: () => request<EdaReport>("/reports/eda"),
  getReportJson: (reportType: string, mealSlot?: string) => {
    const sp = new URLSearchParams({ report_type: reportType, export_format: "json" });
    if (mealSlot) sp.set("meal_slot", mealSlot);
    return request<ReportTableResponse>(`/reports/generate?${sp.toString()}`);
  },
};
