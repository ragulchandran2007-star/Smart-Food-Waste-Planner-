import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ChefHat,
  Check,
  Edit3,
  AlertTriangle,
  Sparkles,
  FileText,
  Clock,
  Info,
  HelpCircle,
  Sliders,
  LogIn,
  X,
} from "lucide-react";
import { api, downloadAuthenticatedFile, getNextServiceDate } from "../services/api";
import type { PreparationPlan } from "../types";
import { useToast } from "../components/ToastContext";
import { useAuth } from "../components/AuthContext";
import { AssumptionsBadge } from "../components/AssumptionsBadge";
import { ExplainDrawer } from "../components/ExplainDrawer";
import { Badge, Card, EmptyState, ErrorState, SkeletonRows, UncertaintyBar } from "../components/ui";

export const TodayPrepSheetPage: React.FC = () => {
  const { user, isManager } = useAuth();
  const userKey = user?.email || user?.username || "anon";
  const prefKey = `sc_prep_prefs_${userKey}`;
  const guideKey = `sc_hide_welcome_guide_${userKey}`;

  const readPrefs = () => {
    try {
      const raw = sessionStorage.getItem(prefKey);
      return raw ? (JSON.parse(raw) as Partial<{ planDate: string; mealSlot: string; policyName: string; shortagePenalty: number }>) : {};
    } catch {
      return {};
    }
  };

  const [planDate, setPlanDate] = useState<string>(() => readPrefs().planDate || getNextServiceDate());
  const [mealSlot, setMealSlot] = useState<string>(() => readPrefs().mealSlot || "");
  const [policyName, setPolicyName] = useState<string>(() => readPrefs().policyName || "Balanced");
  const [shortagePenaltyInput, setShortagePenaltyInput] = useState<string>(() =>
    String(readPrefs().shortagePenalty ?? 25),
  );
  const shortagePenalty = shortagePenaltyInput.trim() === "" ? 25 : Number(shortagePenaltyInput);
  const [plans, setPlans] = useState<PreparationPlan[]>([]);
  const [hasDataset, setHasDataset] = useState<boolean>(false);
  const [acceptedIds, setAcceptedIds] = useState<Record<number, boolean>>({});
  const [loading, setLoading] = useState<boolean>(true);
  const [generating, setGenerating] = useState<boolean>(false);
  const [loadingSample, setLoadingSample] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [explainPlan, setExplainPlan] = useState<PreparationPlan | null>(null);
  const [overrideTarget, setOverrideTarget] = useState<PreparationPlan | null>(null);
  const [overrideQtyInput, setOverrideQtyInput] = useState<string>("0");
  const [overrideReason, setOverrideReason] = useState<string>("");
  const [showGuide, setShowGuide] = useState<boolean>(() => localStorage.getItem(guideKey) !== "1");
  const navigate = useNavigate();

  useEffect(() => {
    try {
      sessionStorage.setItem(prefKey, JSON.stringify({ planDate, mealSlot, policyName, shortagePenalty }));
    } catch {
      // ignore storage quota errors
    }
  }, [prefKey, planDate, mealSlot, policyName, shortagePenalty]);

  const toggleGuide = (open: boolean) => {
    setShowGuide(open);
    if (open) {
      localStorage.removeItem(guideKey);
    } else {
      localStorage.setItem(guideKey, "1");
    }
  };

  const { addToast } = useToast();

  const loadExisting = async (targetDate = planDate) => {
    setLoading(true);
    setError(null);
    try {
      const [res, statusRes] = await Promise.all([
        api.listPlans(targetDate),
        api.getDataHonestyStatus().catch(() => null),
      ]);
      setPlans(res);
      if (statusRes) {
        setHasDataset(statusRes.real_history_days + statusRes.sample_history_days >= 21);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load prep sheet");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadExisting(planDate);
  }, [planDate]);

  const handleLoadSample = async () => {
    if (loadingSample) return;
    setLoadingSample(true);
    setError(null);
    try {
      const res = await api.loadSampleData();
      addToast(res.message);
      const generated = await api.generatePlan({
        plan_date: planDate,
        meal_slot: mealSlot || undefined,
        policy_name: policyName,
        shortage_penalty_per_unit: shortagePenalty,
      });
      setPlans(generated);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to load sample dataset", "error");
    } finally {
      setLoadingSample(false);
    }
  };

  const handleGenerate = async () => {
    if (!isManager) {
      addToast("Sign in as Demo Manager (top bar) to generate or modify prep plans.", "warning");
      return;
    }
    setGenerating(true);
    setError(null);
    try {
      const res = await api.generatePlan({
        plan_date: planDate,
        meal_slot: mealSlot || undefined,
        policy_name: policyName,
        shortage_penalty_per_unit: shortagePenalty,
      });
      setPlans(res);
      setAcceptedIds({});
      addToast(`Generated ${res.length} prep recommendations for ${planDate} (${policyName})`);
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : "Failed to generate plan";
      setError(msg);
      addToast(msg, "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleOneTapAccept = async (plan: PreparationPlan) => {
    setAcceptedIds((prev) => ({ ...prev, [plan.id]: true }));
    setPlans((cur) => cur.map((p) => (p.id === plan.id ? { ...p, is_accepted: true } : p)));
    try {
      const updated = await api.acceptPlan(plan.id);
      setPlans((cur) => cur.map((p) => (p.id === plan.id ? { ...p, ...updated, is_accepted: true } : p)));
      addToast(`Accepted ${plan.final_qty} units for ${plan.item_name}`);
    } catch (err: unknown) {
      setAcceptedIds((prev) => ({ ...prev, [plan.id]: false }));
      setPlans((cur) => cur.map((p) => (p.id === plan.id ? { ...p, is_accepted: false } : p)));
      addToast(err instanceof Error ? err.message : "Failed to save acceptance", "error");
    }
  };

  const submitOverride = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!overrideTarget) return;
    const parsedQty = Number(overrideQtyInput);
    if (overrideQtyInput.trim() === "" || Number.isNaN(parsedQty) || parsedQty < 0) {
      addToast("Please enter a valid quantity (0 or more).", "error");
      return;
    }
    const prevPlans = plans;
    // Optimistic update with rollback on error
    const optimistic = plans.map((p) =>
      p.id === overrideTarget.id ? { ...p, final_qty: Math.round(parsedQty), is_overridden: true } : p
    );
    setPlans(optimistic);
    try {
      const updated = await api.overridePlan(overrideTarget.id, {
        final_qty: Math.round(parsedQty),
        reason: overrideReason,
        manager_name: "Canteen Manager",
      });
      setPlans((cur) => cur.map((p) => (p.id === updated.id ? updated : p)));
      setAcceptedIds((prev) => ({ ...prev, [updated.id]: true }));
      addToast(`Adjusted ${updated.item_name}: ${updated.recommended_qty} -> ${updated.final_qty}`);
      setOverrideTarget(null);
      setOverrideReason("");
    } catch (err: unknown) {
      setPlans(prevPlans);
      addToast(err instanceof Error ? err.message : "Override failed", "error");
    }
  };

  const visiblePlans = useMemo(
    () => (mealSlot ? plans.filter((p) => p.meal_slot === mealSlot) : plans),
    [plans, mealSlot]
  );

  const totals = useMemo(() => {
    return visiblePlans.reduce(
      (acc, p) => ({
        qty: acc.qty + p.final_qty,
        wasteCost: acc.wasteCost + p.expected_waste_cost,
        lostCost: acc.lostCost + p.expected_lost_sales_cost,
      }),
      { qty: 0, wasteCost: 0, lostCost: 0 }
    );
  }, [visiblePlans]);

  return (
    <div className="space-y-5 pb-16 lg:pb-0">
      {/* First-Time Visitor Quick-Start Guide */}
      {showGuide && (
        <Card className="p-4 sm:p-5 border-emerald-200 dark:border-emerald-900/50 bg-emerald-50/75 dark:bg-emerald-950/30">
          <div className="flex items-start justify-between gap-3">
            <div className="space-y-2.5 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#16A34A]">
                  <Sparkles className="h-3.5 w-3.5" /> Quick Start Guide
                </span>
                <span className="text-xs text-[#64748B] dark:text-slate-400">
                  Plan how much to cook today to cut food waste without running out.
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 text-xs">
                <div className="p-2.5 rounded-lg bg-white/80 dark:bg-slate-900/70 border border-emerald-200/70 dark:border-emerald-800/40">
                  <div className="font-semibold text-[#0F172A] dark:text-white">1. Pick Date &amp; Policy</div>
                  <div className="text-[#64748B] dark:text-slate-400 mt-0.5">
                    Choose a service date, meal slot, and click <strong>Generate Prep Sheet</strong>.
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/80 dark:bg-slate-900/70 border border-emerald-200/70 dark:border-emerald-800/40">
                  <div className="font-semibold text-[#0F172A] dark:text-white">2. Review Prep Quantities</div>
                  <div className="text-[#64748B] dark:text-slate-400 mt-0.5">
                    Check each dish&apos;s safe cooking range and tap <strong>Explain</strong> for plain-English reasons.
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-white/80 dark:bg-slate-900/70 border border-emerald-200/70 dark:border-emerald-800/40 flex flex-col justify-between gap-2">
                  <div>
                    <div className="font-semibold text-[#0F172A] dark:text-white">3. Compare or Save</div>
                    <div className="text-[#64748B] dark:text-slate-400 mt-0.5">
                      Compare waste vs. stock-outs or tap Accept to save your plan.
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => navigate("/settings?tab=simulator")}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-white dark:bg-slate-800 border border-slate-300 dark:border-slate-700 font-semibold text-[#0F172A] dark:text-white hover:bg-slate-50"
                    >
                      <Sliders className="h-3 w-3 text-[#16A34A]" /> Policy Simulator
                    </button>
                    {!isManager && (
                      <button
                        type="button"
                        onClick={() => navigate("/login")}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#16A34A] text-white font-semibold hover:bg-[#059669]"
                      >
                        <LogIn className="h-3 w-3" /> Sign In
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => toggleGuide(false)}
              className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-white/60 dark:hover:bg-slate-800"
              aria-label="Dismiss quick start guide"
              title="Dismiss guide"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </Card>
      )}

      {/* 7 a.m. Kitchen Control Header */}
      <Card className="p-4 sm:p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base sm:text-lg font-bold text-[#0F172A] dark:text-white">
                Today&apos;s Kitchen Prep Sheet
              </h2>
            </div>
            
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!showGuide && (
              <button
                type="button"
                onClick={() => toggleGuide(true)}
                className="inline-flex items-center gap-1 px-2.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                title="Show 3-step quick start guide"
              >
                <HelpCircle className="h-3.5 w-3.5 text-[#16A34A]" /> Guide
              </button>
            )}
            <button
              type="button"
              onClick={() =>
                downloadAuthenticatedFile(
                  "/reports/generate?report_type=preparation_recommendations&export_format=pdf",
                  "kitchen_prep_sheet.pdf",
                ).catch((err) => addToast(err instanceof Error ? err.message : "PDF download failed", "error"))
              }
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
            >
              <FileText className="h-4 w-4 text-[#16A34A]" /> Print Kitchen PDF
            </button>
            <button
              onClick={handleGenerate}
              disabled={generating}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-xs sm:text-sm font-semibold shadow-xs disabled:opacity-50"
            >
              <ChefHat className="h-4 w-4" />
              {generating ? "Optimizing..." : "Generate Prep Sheet"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
          <div>
            <label className="block text-[11px] font-medium text-[#64748B] mb-1">Service Date</label>
            <input
              type="date"
              value={planDate}
              onChange={(e) => setPlanDate(e.target.value)}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-[#64748B] mb-1">Meal Slot</label>
            <select
              value={mealSlot}
              onChange={(e) => setMealSlot(e.target.value)}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value="">All Slots</option>
              <option value="Breakfast">Breakfast</option>
              <option value="Lunch">Lunch</option>
              <option value="Snacks">Snacks</option>
              <option value="Dinner">Dinner</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-[#64748B] mb-1">Policy</label>
            <select
              value={policyName}
              onChange={(e) => setPolicyName(e.target.value)}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value="Conservative">Conservative (Less Waste)</option>
              <option value="Balanced">Balanced (Best Overall Cost)</option>
              <option value="High-Demand">High-Demand (Fewer Stock-Outs)</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-[#64748B] mb-1">Shortage Penalty (₹/unit)</label>
            <input
              type="number"
              min="0"
              max="500"
              step="any"
              value={shortagePenaltyInput}
              onChange={(e) => setShortagePenaltyInput(e.target.value)}
              onBlur={() => {
                if (shortagePenaltyInput.trim() === "") setShortagePenaltyInput("25");
              }}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>
        </div>

        {/* Running Waste vs Lost-Sales Strip */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100 dark:border-slate-800">
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <span>
              Total Planned Units: <strong className="text-sm text-[#0F172A] dark:text-white">{totals.qty}</strong>
            </span>
            <span>
              Est. Waste Cost: <strong className="text-sm text-[#DC2626]">₹{totals.wasteCost.toFixed(0)}</strong>
            </span>
            <span>
              Est. Lost-Sales Cost: <strong className="text-sm text-[#D97706]">₹{totals.lostCost.toFixed(0)}</strong>
            </span>
          </div>
        </div>
      </Card>

      {error && <ErrorState message={error} onRetry={() => loadExisting(planDate)} />}

      {loading ? (
        <SkeletonRows rows={5} />
      ) : visiblePlans.length === 0 ? (
        <div className="space-y-3">
          {hasDataset ? (
            <EmptyState
              title={`No Prep Sheet for ${planDate} yet`}
              description="Your menu items and sales history are ready. Click below to generate today's kitchen prep recommendations."
              actionLabel={generating ? "Optimizing..." : "Generate Prep Sheet"}
              onAction={handleGenerate}
            />
          ) : (
            <EmptyState
              title={`No Prep Sheet for ${planDate} yet`}
              description="Load our 56-day sample canteen dataset to populate menu items, daily sales, events, and forecasts—or add your own items in Food Inventory."
              actionLabel={loadingSample ? "Loading & Generating..." : "Load Sample Dataset"}
              onAction={handleLoadSample}
            />
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {visiblePlans.map((p) => {
            const isAccepted = Boolean(p.is_accepted || acceptedIds[p.id]);
            const twoBatch = p.explanation.includes("two batches");
            const highRisk = p.censoring_warning || p.expected_shortage >= 3;

            return (
              <Card
                key={p.id}
                className={`p-4 sm:p-5 flex flex-col justify-between gap-4 transition-all ${
                  isAccepted ? "ring-2 ring-[#16A34A]/50 border-[#16A34A]" : ""
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-[#64748B]">{p.item_code}</span>
                      <Badge variant="slate">{p.meal_slot}</Badge>
                    </div>
                    <h3 className="text-base font-bold mt-1">{p.item_name}</h3>
                    <div className="flex flex-wrap gap-1.5 mt-2">
                      {p.censoring_warning && (
                        <Badge variant="amber">
                          <AlertTriangle className="h-3 w-3" /> Censoring Alert
                        </Badge>
                      )}
                      {highRisk && !p.censoring_warning && (
                        <Badge variant="amber">Stock-Out Risk</Badge>
                      )}
                      {p.shelf_life_hours <= 4 && (
                        <Badge variant="red">
                          <Clock className="h-3 w-3" /> {p.shelf_life_hours}h Shelf Life
                        </Badge>
                      )}
                      {twoBatch && <Badge variant="emerald">Prepare in 2 Batches</Badge>}
                      {p.is_overridden && <Badge variant="navy">Manager Overridden</Badge>}
                    </div>
                  </div>

                  {/* Hero Quantity */}
                  <div className="text-right shrink-0">
                    <div className="text-[11px] uppercase tracking-wide text-[#64748B] font-medium">Prep Qty</div>
                    <div className="text-3xl font-extrabold bg-gradient-to-br from-[#16A34A] to-[#059669] dark:from-emerald-400 dark:to-teal-300 bg-clip-text text-transparent leading-none mt-0.5">
                      {p.final_qty}
                    </div>
                    {p.is_overridden && (
                      <div className="text-[11px] text-[#64748B] line-through mt-0.5">Rec: {p.recommended_qty}</div>
                    )}
                  </div>
                </div>

                <UncertaintyBar
                  lower={p.lower_bound}
                  point={p.predicted_demand}
                  upper={p.upper_bound}
                  recommended={p.final_qty}
                  maxCap={p.max_prep_capacity}
                />

                <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100 dark:border-slate-800">
                  <button
                    onClick={() => setExplainPlan(p)}
                    className="inline-flex items-center gap-1 text-xs font-medium text-[#64748B] hover:text-[#16A34A]"
                  >
                    <Info className="h-3.5 w-3.5" /> Explain
                  </button>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        if (!isManager) {
                          addToast("Sign in as Demo Manager to adjust quantities.", "warning");
                          return;
                        }
                        setOverrideTarget(p);
                        setOverrideQtyInput(String(p.final_qty));
                      }}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                    >
                      <Edit3 className="h-3.5 w-3.5" /> Adjust
                    </button>
                    <button
                      onClick={() => handleOneTapAccept(p)}
                      className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                        isAccepted
                          ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/60 dark:text-emerald-200"
                          : "bg-[#0F172A] hover:bg-slate-800 text-white dark:bg-[#16A34A]"
                      }`}
                    >
                      <Check className="h-3.5 w-3.5" /> {isAccepted ? "Accepted" : "Accept"}
                    </button>
                  </div>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <ExplainDrawer plan={explainPlan} onClose={() => setExplainPlan(null)} />

      {overrideTarget && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <Card className="max-w-md w-full p-6">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold">Adjust Prep: {overrideTarget.item_name}</h2>
              <button onClick={() => setOverrideTarget(null)} aria-label="Close"><X className="h-5 w-5" /></button>
            </div>
            <p className="text-xs text-[#64748B] mb-4">
              System recommended <strong>{overrideTarget.recommended_qty}</strong> units (capacity max: {overrideTarget.max_prep_capacity}). Both original and adjusted values are audited.
            </p>
            <form onSubmit={submitOverride} className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-medium mb-1">Final Approved Quantity</label>
                <input
                  type="number"
                  min="0"
                  required
                  value={overrideQtyInput}
                  onChange={(e) => setOverrideQtyInput(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Reason (Mandatory)</label>
                <input
                  type="text"
                  required
                  minLength={3}
                  placeholder="e.g. Hostel mess closed tonight, expecting +20 diners"
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setOverrideTarget(null)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
                <button type="submit" className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium">
                  <Sparkles className="h-4 w-4" /> Save Adjustment
                </button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
};
