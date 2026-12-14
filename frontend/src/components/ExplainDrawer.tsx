import React, { useEffect, useState } from "react";
import { X, ShieldCheck, AlertTriangle, TrendingUp } from "lucide-react";
import { ResponsiveContainer, AreaChart, Area, Tooltip, XAxis } from "recharts";
import { api } from "../services/api";
import type { PreparationPlan } from "../types";
import { Badge, UncertaintyBar } from "./ui";

interface ExplainDrawerProps {
  plan: PreparationPlan | null;
  onClose: () => void;
}

export const ExplainDrawer: React.FC<ExplainDrawerProps> = ({ plan, onClose }) => {
  const [history, setHistory] = useState<Array<{ date: string; sold: number; prepared: number }>>([]);

  useEffect(() => {
    if (!plan) return;
    api
      .listDailyRecords({ item_id: String(plan.item_id), page: "1", page_size: "14" })
      .then((res) => {
        const pts = res.items
          .slice()
          .reverse()
          .map((r) => ({ date: r.service_date.slice(5), sold: r.units_sold, prepared: r.units_prepared }));
        setHistory(pts);
      })
      .catch(() => setHistory([]));
  }, [plan?.id]);

  if (!plan) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/40 backdrop-blur-[1px]" role="dialog" aria-modal="true">
      <div className="w-full max-w-md bg-white dark:bg-slate-900 h-full shadow-2xl border-l border-slate-200 dark:border-slate-800 flex flex-col">
        <div className="p-5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div>
            <div className="text-xs text-[#64748B] font-mono">{plan.item_code} · {plan.meal_slot}</div>
            <h2 className="text-lg font-bold">{plan.item_name}</h2>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Close explanation drawer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5 text-sm">
          {/* Plain-language summary first */}
          <div className="rounded-xl bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 p-4">
            <div className="text-xs font-semibold text-emerald-900 dark:text-emerald-200 uppercase tracking-wide">
              Why {plan.recommended_qty} units?
            </div>
            <p className="text-sm text-slate-800 dark:text-slate-200 mt-1.5 leading-relaxed">
              Expected demand is <strong>{plan.predicted_demand}</strong> units (80% range{" "}
              <strong>{plan.lower_bound}–{plan.upper_bound}</strong>). Under the{" "}
              <strong>{plan.policy_name}</strong> policy with a{" "}
              <strong>₹{plan.shortage_penalty_used}/unit</strong> shortage penalty, preparing{" "}
              <strong>{plan.recommended_qty}</strong> balances an expected leftover of{" "}
              <strong>{plan.expected_leftover}</strong> units against{" "}
              <strong>{plan.expected_shortage}</strong> expected unmet units.
            </p>
          </div>

          {plan.censoring_warning && (
            <div className="rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 p-3.5 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2">
              <AlertTriangle className="h-4 w-4 text-[#F59E0B] shrink-0 mt-0.5" />
              <span>{plan.censoring_note}</span>
            </div>
          )}

          <div>
            <div className="text-xs font-semibold text-[#64748B] mb-2">Confidence Range vs. Capacity</div>
            <UncertaintyBar
              lower={plan.lower_bound}
              point={plan.predicted_demand}
              upper={plan.upper_bound}
              recommended={plan.final_qty}
              maxCap={plan.max_prep_capacity}
            />
          </div>

          {/* 14-day history sparkline */}
          {history.length > 0 && (
            <div>
              <div className="text-xs font-semibold text-[#64748B] mb-2 flex items-center gap-1.5">
                <TrendingUp className="h-3.5 w-3.5 text-[#16A34A]" /> Recent 14-Day Sales History (Synthetic + Spot)
              </div>
              <div className="h-32 w-full rounded-lg border border-slate-200 dark:border-slate-800 p-2">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={history}>
                    <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Area type="monotone" dataKey="sold" stroke="#16A34A" fill="#16A34A" fillOpacity={0.2} name="Sold" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Math & Constraints Second */}
          <div className="space-y-2 border-t border-slate-200 dark:border-slate-800 pt-4">
            <div className="text-xs font-semibold text-[#64748B] flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-[#16A34A]" /> Decision Math & NFR-01 Constraints
            </div>
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-[#64748B]">Exp. Waste Cost</div>
                <div className="font-bold text-[#DC2626] mt-0.5">₹{plan.expected_waste_cost}</div>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-[#64748B]">Exp. Lost-Sales Cost</div>
                <div className="font-bold text-[#F59E0B] mt-0.5">₹{plan.expected_lost_sales_cost}</div>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-[#64748B]">Shelf Life / Perishability</div>
                <div className="font-semibold mt-0.5">{plan.shelf_life_hours}h · {plan.perishability}</div>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                <div className="text-[#64748B]">Max Capacity</div>
                <div className="font-semibold mt-0.5">{plan.max_prep_capacity} units</div>
              </div>
            </div>
            <p className="text-xs text-[#64748B] bg-slate-50 dark:bg-slate-800/40 p-3 rounded-lg leading-relaxed">
              {plan.explanation}
            </p>
            <div className="flex flex-wrap gap-1.5 pt-1">
              <Badge variant="emerald">NFR-01 Safe Bounds</Badge>
              <Badge variant="slate">Empirical Conformal Quantiles</Badge>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
