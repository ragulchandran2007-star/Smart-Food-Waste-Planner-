import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { api } from "../services/api";
import { CostAssumption } from "../types";
import { useToast } from "../components/ToastContext";

export const SettingsPage: React.FC = () => {
  const [form, setForm] = useState<CostAssumption | null>(null);
  const { addToast } = useToast();

  useEffect(() => {
    api.getAssumptions().then(setForm).catch((e) => addToast(e.message, "error"));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    try {
      const updated = await api.updateAssumptions({
        shortage_penalty_per_unit: Number(form.shortage_penalty_per_unit),
        waste_disposal_cost_per_unit: Number(form.waste_disposal_cost_per_unit),
        conservative_service_level: Number(form.conservative_service_level),
        balanced_service_level: Number(form.balanced_service_level),
        high_demand_service_level: Number(form.high_demand_service_level),
        time_horizon_days: Number(form.time_horizon_days),
      });
      setForm(updated);
      addToast("Cost assumptions & Newsvendor parameters saved.");
    } catch (e: any) {
      addToast(e.message, "error");
    }
  };

  if (!form) return <div className="p-6 text-sm text-[#64748B]">Loading settings...</div>;

  return (
    <div className="max-w-2xl bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-6">
      <h2 className="text-base font-semibold mb-1">Cost Assumptions & Policy Parameters (NFR-02)</h2>
      <p className="text-xs text-[#64748B] mb-5">
        All savings estimates, Newsvendor recommendations, and policy simulations declare these explicit cost assumptions.
      </p>
      <form onSubmit={handleSave} className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
        <div>
          <label className="block text-xs font-medium mb-1">Default Shortage Penalty (₹ / unit)</label>
          <input
            type="number"
            min="0"
            step="1"
            value={form.shortage_penalty_per_unit}
            onChange={(e) => setForm({ ...form, shortage_penalty_per_unit: Number(e.target.value) })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Waste Disposal Cost (₹ / unit)</label>
          <input
            type="number"
            min="0"
            step="0.5"
            value={form.waste_disposal_cost_per_unit}
            onChange={(e) => setForm({ ...form, waste_disposal_cost_per_unit: Number(e.target.value) })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Conservative Service Level (0–1)</label>
          <input
            type="number"
            min="0.1"
            max="0.95"
            step="0.02"
            value={form.conservative_service_level}
            onChange={(e) => setForm({ ...form, conservative_service_level: Number(e.target.value) })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Balanced Service Level (0–1)</label>
          <input
            type="number"
            min="0.1"
            max="0.95"
            step="0.02"
            value={form.balanced_service_level}
            onChange={(e) => setForm({ ...form, balanced_service_level: Number(e.target.value) })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">High-Demand Service Level (0–1)</label>
          <input
            type="number"
            min="0.1"
            max="0.98"
            step="0.02"
            value={form.high_demand_service_level}
            onChange={(e) => setForm({ ...form, high_demand_service_level: Number(e.target.value) })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
          />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Default Horizon (Days)</label>
          <input
            type="number"
            min="7"
            max="365"
            value={form.time_horizon_days}
            onChange={(e) => setForm({ ...form, time_horizon_days: Number(e.target.value) })}
            className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
          />
        </div>
        <div className="sm:col-span-2 flex justify-end pt-2">
          <button type="submit" className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] text-white font-medium">
            <Save className="h-4 w-4" /> Save Assumptions
          </button>
        </div>
      </form>
    </div>
  );
};
