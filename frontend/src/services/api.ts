const API_BASE = "/api/v1";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(options?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...options?.headers,
    },
    ...options,
  });

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) {
        msg = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getDashboard: (rangeKey: string, startDate?: string, endDate?: string) => {
    const params = new URLSearchParams({ range_key: rangeKey });
    if (startDate) params.set("start_date", startDate);
    if (endDate) params.set("end_date", endDate);
    return request<any>(`/dashboard/summary?${params.toString()}`);
  },

  listFoodItems: (params?: { search?: string; meal_slot?: string; active_only?: boolean }) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.meal_slot) sp.set("meal_slot", params.meal_slot);
    if (params?.active_only) sp.set("active_only", "true");
    return request<any[]>(`/food-items?${sp.toString()}`);
  },
  createFoodItem: (body: any) => request<any>("/food-items", { method: "POST", body: JSON.stringify(body) }),
  updateFoodItem: (id: number, body: any) => request<any>(`/food-items/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteFoodItem: (id: number) => request<any>(`/food-items/${id}`, { method: "DELETE" }),

  listDailyRecords: (params: Record<string, string>) => {
    const sp = new URLSearchParams(params);
    return request<any>(`/daily-records?${sp.toString()}`);
  },
  createDailyRecord: (body: any) => request<any>("/daily-records", { method: "POST", body: JSON.stringify(body) }),
  updateDailyRecord: (id: number, body: any) => request<any>(`/daily-records/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  previewCsvImport: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<any>("/daily-records/import/preview", { method: "POST", body: fd });
  },
  commitCsvImport: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return request<any>("/daily-records/import/commit", { method: "POST", body: fd });
  },

  listEvents: () => request<any[]>("/events"),
  createEvent: (body: any) => request<any>("/events", { method: "POST", body: JSON.stringify(body) }),
  updateEvent: (id: number, body: any) => request<any>(`/events/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  cancelEvent: (id: number) => request<any>(`/events/${id}/cancel`, { method: "POST" }),

  trainModel: (censoringStrategy = "exclude_censored_from_fit") =>
    request<any>("/ml/train", { method: "POST", body: JSON.stringify({ censoring_strategy: censoringStrategy }) }),
  getActiveModel: () => request<any>("/ml/models/active"),
  getModelHistory: () => request<any[]>("/ml/models/history"),
  generateForecast: (body: { target_date: string; meal_slot?: string }) =>
    request<any[]>("/ml/forecast", { method: "POST", body: JSON.stringify(body) }),
  listForecasts: (targetDate?: string) =>
    request<any[]>(`/ml/forecasts${targetDate ? `?target_date=${targetDate}` : ""}`),

  generatePlan: (body: { plan_date: string; meal_slot?: string; policy_name: string; shortage_penalty_per_unit?: number }) =>
    request<any[]>("/planner/generate", { method: "POST", body: JSON.stringify(body) }),
  listPlans: (planDate?: string) =>
    request<any[]>(`/planner/plans${planDate ? `?plan_date=${planDate}` : ""}`),
  overridePlan: (planId: number, body: { final_qty: number; reason: string; manager_name?: string }) =>
    request<any>(`/planner/plans/${planId}/override`, { method: "POST", body: JSON.stringify(body) }),
  listOverrides: () => request<any[]>("/planner/overrides"),

  getAssumptions: () => request<any>("/planner/assumptions"),
  updateAssumptions: (body: any) => request<any>("/planner/assumptions", { method: "PUT", body: JSON.stringify(body) }),

  runSimulation: (body: { shortage_penalty_per_unit: number; waste_disposal_cost_per_unit: number; horizon_days: number }) =>
    request<any>("/simulator/run", { method: "POST", body: JSON.stringify(body) }),
  getSimulationHistory: () => request<any[]>("/simulator/history"),

  getEdaReport: () => request<any>("/reports/eda"),
  generateEdaFigures: () => request<any>("/reports/eda/figures", { method: "POST" }),
  getReportJson: (reportType: string, mealSlot?: string) => {
    const sp = new URLSearchParams({ report_type: reportType, export_format: "json" });
    if (mealSlot) sp.set("meal_slot", mealSlot);
    return request<any>(`/reports/generate?${sp.toString()}`);
  },
};
