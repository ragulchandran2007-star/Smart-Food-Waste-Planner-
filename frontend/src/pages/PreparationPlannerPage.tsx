import React, { useEffect, useState } from "react";
import { ChefHat, Edit3, AlertTriangle, Info, X } from "lucide-react";
import { api } from "../services/api";
import { PreparationPlan } from "../types";
import { useToast } from "../components/ToastContext";

export const PreparationPlannerPage: React.FC = () => {
  const [planDate, setPlanDate] = useState("2026-12-09");
  const [mealSlot, setMealSlot] = useState("");
  const [policyName, setPolicyName] = useState("Balanced");
  const [shortagePenalty, setShortagePenalty] = useState<number>(25);
  const [plans, setPlans] = useState<PreparationPlan[]>([]);
  const [loading, setLoading] = useState(false);

  const [overrideTarget, setOverrideTarget] = useState<PreparationPlan | null>(null);
  const [overrideQty, setOverrideQty] = useState<number>(0);
  const [overrideReason, setOverrideReason] = useState("");
  const [selectedExplanation, setSelectedExplanation] = useState<string | null>(null);
  const { addToast } = useToast();

  const generate = async () => {
    setLoading(true);
    try {
      const res = await api.generatePlan({
        plan_date: planDate,
        meal_slot: mealSlot || undefined,
        policy_name: policyName,
        shortage_penalty_per_unit: shortagePenalty,
      });
      setPlans(res);
      addToast(`Generated ${res.length} preparation plans for ${planDate} (${policyName})`);
    } catch (e: any) {
      addToast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.listPlans(planDate).then((res) => {
      if (res.length > 0) setPlans(res);
      else generate();
    });
  }, []);

  const submitOverride = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!overrideTarget) return;
    try {
      const updated = await api.overridePlan(overrideTarget.id, {
        final_qty: Number(overrideQty),
        reason: overrideReason,
        manager_name: "Canteen Manager",
      });
      setPlans((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      addToast(`Overrode ${updated.item_name}: ${updated.recommended_qty} -> ${updated.final_qty}`);
      setOverrideTarget(null);
      setOverrideReason("");
    } catch (e: any) {
      addToast(e.message, "error");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3 bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label className="block text-[11px] text-[#64748B] font-medium">Plan Date</label>
            <input
              type="date"
              value={planDate}
              onChange={(e) => setPlanDate(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>
          <div>
            <label className="block text-[11px] text-[#64748B] font-medium">Meal Slot</label>
            <select
              value={mealSlot}
              onChange={(e) => setMealSlot(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value="">All Slots</option>
              <option value="Breakfast">Breakfast</option>
              <option value="Lunch">Lunch</option>
              <option value="Snacks">Snacks</option>
              <option value="Dinner">Dinner</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-[#64748B] font-medium">Preparation Policy</label>
            <select
              value={policyName}
              onChange={(e) => setPolicyName(e.target.value)}
              className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value="Conservative">Conservative (Waste-Averse)</option>
              <option value="Balanced">Balanced (Newsvendor Optimal)</option>
              <option value="High-Demand">High-Demand (Stock-Out-Averse)</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] text-[#64748B] font-medium">Shortage Penalty (₹/unit)</label>
            <input
              type="number"
              min="0"
              max="500"
              value={shortagePenalty}
              onChange={(e) => setShortagePenalty(Number(e.target.value))}
              className="px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm w-28"
            />
          </div>
        </div>

        <button
          onClick={generate}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-medium"
        >
          <ChefHat className="h-4 w-4" />
          {loading ? "Optimizing..." : "Generate Recommendations"}
        </button>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Food Item</th>
                <th className="px-4 py-3 text-right">Predicted</th>
                <th className="px-4 py-3 text-right">Recommended Prep</th>
                <th className="px-4 py-3 text-right">80% Interval</th>
                <th className="px-4 py-3 text-right">Exp. Waste</th>
                <th className="px-4 py-3 text-right">Exp. Shortage</th>
                <th className="px-4 py-3 text-right">Exp. Cost (₹)</th>
                <th className="px-4 py-3 text-right">Final Approved</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {plans.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30">
                  <td className="px-4 py-3">
                    <div className="font-semibold flex items-center gap-1.5">
                      {p.item_name}
                      {p.censoring_warning && (
                        <span title={p.censoring_note || "Stock-out censoring warning"}>
                          <AlertTriangle className="h-3.5 w-3.5 text-[#F59E0B]" />
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-[#64748B]">
                      {p.meal_slot} · {p.perishability} ({p.shelf_life_hours}h)
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right">{p.predicted_demand}</td>
                  <td className="px-4 py-3 text-right font-bold text-[#059669]">{p.recommended_qty}</td>
                  <td className="px-4 py-3 text-right text-xs text-[#64748B]">
                    [{p.lower_bound}, {p.upper_bound}]
                  </td>
                  <td className="px-4 py-3 text-right text-[#F59E0B]">{p.expected_leftover}</td>
                  <td className="px-4 py-3 text-right text-[#DC2626]">{p.expected_shortage}</td>
                  <td className="px-4 py-3 text-right font-medium">₹{p.expected_total_cost}</td>
                  <td className="px-4 py-3 text-right">
                    <span
                      className={`px-2.5 py-1 rounded-lg font-bold text-xs ${
                        p.is_overridden
                          ? "bg-amber-100 text-amber-900 border border-amber-300"
                          : "bg-emerald-100 text-emerald-900"
                      }`}
                    >
                      {p.final_qty} {p.is_overridden ? "(Overridden)" : ""}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        onClick={() => setSelectedExplanation(p.explanation)}
                        className="p-1.5 rounded hover:bg-slate-100 text-slate-600"
                        title="View Newsvendor Explanation"
                      >
                        <Info className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => {
                          setOverrideTarget(p);
                          setOverrideQty(p.final_qty);
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-[#101828] text-white text-xs font-medium"
                      >
                        <Edit3 className="h-3 w-3" /> Override
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {selectedExplanation && (
        <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-4 flex items-start justify-between text-xs text-emerald-950">
          <div>
            <div className="font-semibold mb-1">Newsvendor Optimization Explanation</div>
            <div>{selectedExplanation}</div>
          </div>
          <button onClick={() => setSelectedExplanation(null)}><X className="h-4 w-4" /></button>
        </div>
      )}

      {overrideTarget && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-6 shadow-xl">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold">Manager Override: {overrideTarget.item_name}</h2>
              <button onClick={() => setOverrideTarget(null)}><X className="h-5 w-5" /></button>
            </div>
            <p className="text-xs text-[#64748B] mb-4">
              System recommended <strong>{overrideTarget.recommended_qty}</strong> units (capacity max: {overrideTarget.max_prep_capacity}). Both original and overridden values are preserved in the audit log.
            </p>
            <form onSubmit={submitOverride} className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-medium mb-1">Final Approved Quantity</label>
                <input
                  type="number"
                  required
                  value={overrideQty}
                  onChange={(e) => setOverrideQty(Number(e.target.value))}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Override Reason (Mandatory)</label>
                <input
                  type="text"
                  required
                  minLength={3}
                  placeholder="e.g. Hostel mess maintenance tonight, expecting +20 diners"
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setOverrideTarget(null)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium">Save Override</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
