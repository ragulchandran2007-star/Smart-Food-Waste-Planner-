import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Save, RotateCcw, Sliders, Settings as SettingsIcon, User as UserIcon, LogOut, Trash2 } from "lucide-react";
import { api } from "../services/api";
import type { CostAssumption } from "../types";
import { useToast } from "../components/ToastContext";
import { useAuth } from "../components/AuthContext";
import { Card, PageIntro } from "../components/ui";
import { CostSimulatorPage } from "./CostSimulatorPage";

export const SettingsPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialTab = searchParams.get("tab");
  const [tab, setTab] = useState<"cost" | "simulator" | "account">(
    initialTab === "simulator" ? "simulator" : initialTab === "account" ? "account" : "cost"
  );
  const [form, setForm] = useState<CostAssumption | null>(null);
  const [resetting, setResetting] = useState(false);
  const [deleteConfirmText, setDeleteConfirmText] = useState("");
  const [deleting, setDeleting] = useState(false);
  const { addToast } = useToast();
  const { user, isManager, logout } = useAuth();

  useEffect(() => {
    if (tab === "cost" && !form) {
      api.getAssumptions().then(setForm).catch((e: unknown) => addToast(e instanceof Error ? e.message : "Failed to load", "error"));
    }
  }, [tab]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    if (!isManager) {
      addToast("Sign in as a Manager to update cost assumptions.", "warning");
      return;
    }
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
      addToast("Cost assumptions & policy parameters saved.");
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Save failed", "error");
    }
  };

  const handleResetDemo = async () => {
    setResetting(true);
    try {
      const res = await api.loadSampleData();
      addToast(res.message);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Load failed", "error");
    } finally {
      setResetting(false);
    }
  };

  const handleLogout = () => {
    logout();
    addToast("Signed out.");
    navigate("/login");
  };

  const handleDeleteAccount = async (e: React.FormEvent) => {
    e.preventDefault();
    if (deleteConfirmText.trim().toUpperCase() !== "DELETE") {
      addToast("Please type DELETE to confirm account deletion.", "warning");
      return;
    }
    setDeleting(true);
    try {
      const res = await api.deleteAccount();
      logout();
      addToast(res.message);
      navigate("/login");
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to delete account", "error");
    } finally {
      setDeleting(false);
    }
  };

  if (tab === "cost" && !form) return <div className="p-6 text-sm text-[#64748B]">Loading settings...</div>;

  return (
    <div className="space-y-6 pb-16 lg:pb-0">
      <PageIntro
        title="Settings & Policy Simulator"
        description="Set your waste & shortage costs, or test Conservative, Balanced, and High-Demand plans in the Policy Simulator."
      />
      <div className="inline-flex p-1 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "cost"}
          onClick={() => { setTab("cost"); setSearchParams({}); }}
          className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
            tab === "cost"
              ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-xs"
              : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
          }`}
        >
          <SettingsIcon className="h-3.5 w-3.5 text-[#16A34A]" /> Cost Settings
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "simulator"}
          onClick={() => { setTab("simulator"); setSearchParams({ tab: "simulator" }); }}
          className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
            tab === "simulator"
              ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-xs"
              : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
          }`}
        >
          <Sliders className="h-3.5 w-3.5 text-[#16A34A]" /> Policy Simulator
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "account"}
          onClick={() => { setTab("account"); setSearchParams({ tab: "account" }); }}
          className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
            tab === "account"
              ? "bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-xs"
              : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
          }`}
        >
          <UserIcon className="h-3.5 w-3.5 text-[#16A34A]" /> Account
        </button>
      </div>

      {tab === "simulator" ? (
        <CostSimulatorPage />
      ) : tab === "account" ? (
        <div className="space-y-6 max-w-2xl">
          <Card className="p-6 space-y-4">
            <div>
              <h2 className="text-base font-semibold">Account Details</h2>
              <p className="text-xs text-[#64748B] mt-0.5">Manage your active session and account.</p>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <div className="text-[11px] text-[#64748B]">Name</div>
                <div className="font-semibold mt-0.5">{user?.full_name || user?.username || "Guest"}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <div className="text-[11px] text-[#64748B]">Email / Username</div>
                <div className="font-semibold mt-0.5 truncate">{user?.email || user?.username || "-"}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <div className="text-[11px] text-[#64748B]">Role</div>
                <div className="font-semibold capitalize mt-0.5">{user?.role || "viewer"}</div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700">
                <div className="text-[11px] text-[#64748B]">Sign-In Method</div>
                <div className="font-semibold capitalize mt-0.5">{user?.auth_provider || "local"}</div>
              </div>
            </div>
            <div className="pt-2">
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-semibold hover:bg-slate-50 dark:hover:bg-slate-800"
              >
                <LogOut className="h-4 w-4 text-[#16A34A]" /> Log Out
              </button>
            </div>
          </Card>

          <Card className="p-6 border border-red-200 dark:border-red-900/60 space-y-3">
            <div>
              <h3 className="text-sm font-semibold text-[#DC2626]">Delete Account</h3>
              <p className="text-xs text-[#64748B] mt-0.5">
                Permanently delete your account and personal canteen workspace. This action cannot be undone.
              </p>
            </div>
            <form onSubmit={handleDeleteAccount} className="flex flex-wrap items-center gap-3">
              <input
                type="text"
                value={deleteConfirmText}
                onChange={(e) => setDeleteConfirmText(e.target.value)}
                placeholder="Type DELETE to confirm"
                aria-label="Type DELETE to confirm account deletion"
                className="px-3 py-2 rounded-lg border border-red-200 dark:border-red-900 bg-transparent text-xs w-52"
              />
              <button
                type="submit"
                disabled={deleting || deleteConfirmText.trim().toUpperCase() !== "DELETE"}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#DC2626] hover:bg-red-700 text-white text-xs font-semibold disabled:opacity-50"
              >
                <Trash2 className="h-4 w-4" /> {deleting ? "Deleting..." : "Delete Account"}
              </button>
            </form>
          </Card>
        </div>
      ) : (
        <div className="space-y-6 max-w-2xl">
          {form && (
          <Card className="p-6">
        <h2 className="text-base font-semibold mb-1">Cost Assumptions &amp; Policy Parameters</h2>
        <p className="text-xs text-[#64748B] mb-5">
          All savings estimates, prep recommendations, and policy simulations declare these explicit cost assumptions.
        </p>
        <form onSubmit={handleSave} className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
          <div>
            <label className="block text-xs font-medium mb-1">Default Shortage Penalty (₹ / unit)</label>
            <input type="number" min="0" step="any" value={form.shortage_penalty_per_unit} onChange={(e) => setForm({ ...form, shortage_penalty_per_unit: e.target.value as unknown as number })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Waste Disposal Cost (₹ / unit)</label>
            <input type="number" min="0" step="any" value={form.waste_disposal_cost_per_unit} onChange={(e) => setForm({ ...form, waste_disposal_cost_per_unit: e.target.value as unknown as number })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Conservative Service Level (0–1)</label>
            <input type="number" min="0.1" max="0.95" step="0.02" value={form.conservative_service_level} onChange={(e) => setForm({ ...form, conservative_service_level: e.target.value as unknown as number })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Balanced Service Level (0–1)</label>
            <input type="number" min="0.1" max="0.95" step="0.02" value={form.balanced_service_level} onChange={(e) => setForm({ ...form, balanced_service_level: e.target.value as unknown as number })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">High-Demand Service Level (0–1)</label>
            <input type="number" min="0.1" max="0.98" step="0.02" value={form.high_demand_service_level} onChange={(e) => setForm({ ...form, high_demand_service_level: e.target.value as unknown as number })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Default Horizon (Days)</label>
            <input type="number" min="7" max="365" value={form.time_horizon_days} onChange={(e) => setForm({ ...form, time_horizon_days: e.target.value as unknown as number })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
          </div>
          <div className="sm:col-span-2 flex justify-end pt-2">
            <button type="submit" className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] text-white font-medium">
              <Save className="h-4 w-4" /> Save Assumptions
            </button>
          </div>
        </form>
      </Card>
          )}

      <Card className="p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-sm font-semibold">Load Sample Dataset</h3>
          <p className="text-xs text-[#64748B] mt-0.5">Populate your workspace with 8 menu items, 54-day synthetic + 2-day observed spot records, events, and a trained forecast model.</p>
        </div>
        <button
          onClick={handleResetDemo}
          disabled={resetting}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
        >
          <RotateCcw className="h-4 w-4" /> {resetting ? "Loading..." : "Load Sample Dataset"}
        </button>
      </Card>
        </div>
      )}
    </div>
  );
};
