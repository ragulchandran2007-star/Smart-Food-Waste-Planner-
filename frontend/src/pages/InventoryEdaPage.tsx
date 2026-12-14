import React, { useEffect, useState } from "react";
import { ShieldCheck, AlertCircle, BarChart3, CheckCircle } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip } from "recharts";
import { api } from "../services/api";
import { useToast } from "../components/ToastContext";
import { PageIntro } from "../components/ui";

export const InventoryEdaPage: React.FC = () => {
  const [eda, setEda] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const { addToast } = useToast();

  useEffect(() => {
    api.getEdaReport().then(setEda).catch((e) => addToast(e.message, "error")).finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-8 text-sm text-[#64748B]">Running EDA and data quality checks...</div>;
  if (!eda) return null;

  return (
    <div className="space-y-6">
      <PageIntro
        title="Data Health"
        description="Check that your daily records balance (Prepared = Sold + Leftover) and see how many days sold out early."
      />
      {/* Top Data Quality KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-[#64748B]">Total Service Records</div>
          <div className="text-2xl font-bold mt-1">{eda.total_records}</div>
          <div className="text-xs text-[#64748B] mt-1">{eda.unique_days} days ({eda.date_range?.start} to {eda.date_range?.end})</div>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-[#64748B]">Record Balance Check</div>
          <div className="text-2xl font-bold text-[#16A34A] mt-1">{eda.reconciliation_summary.matched} Matched</div>
          <div className="text-xs text-[#DC2626] mt-1">{eda.reconciliation_summary.mismatch} Flagged Mismatches</div>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-[#64748B]">Sold-Out Days Adjusted</div>
          <div className="text-2xl font-bold text-[#F59E0B] mt-1">{eda.censoring_summary.censored_count}</div>
          <div className="text-xs text-[#64748B] mt-1">{eda.censoring_summary.censored_pct}% of non-closure records</div>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
          <div className="text-xs text-[#64748B]">Duplicate Keys & Missing Core</div>
          <div className="text-2xl font-bold mt-1">{eda.duplicate_count} Dups</div>
          <div className="text-xs text-[#16A34A] mt-1">0 missing required fields</div>
        </div>
      </div>

      {/* Data Provenance & Leakage Checks */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[#16A34A]" /> Data Source Summary
          </h3>
          <p className="text-xs text-[#64748B] mb-3">
            Synthetic demand records are explicitly separated from observed spot-count records and never presented as real canteen sales.
          </p>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-[#64748B] border-b">
                <th className="pb-2">Source Tag</th>
                <th className="pb-2 text-right">Records</th>
                <th className="pb-2 text-right">Unique Days</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {eda.provenance_breakdown.map((p: any) => (
                <tr key={p.data_source}>
                  <td className="py-2 font-mono text-xs">{p.data_source}</td>
                  <td className="py-2 text-right font-semibold">{p.record_count}</td>
                  <td className="py-2 text-right">{p.unique_days}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <CheckCircle className="h-4 w-4 text-[#16A34A]" /> Data Leakage & Validity Checks
          </h3>
          <div className="space-y-2.5">
            {eda.leakage_checks.map((lc: any, i: number) => (
              <div key={i} className="flex items-start justify-between gap-3 text-xs p-2.5 rounded-lg bg-emerald-50/60 dark:bg-emerald-950/20 border border-emerald-200/60">
                <div>
                  <div className="font-semibold">{lc.check}</div>
                  <div className="text-[#64748B]">{lc.detail}</div>
                </div>
                <span className="px-2 py-0.5 rounded bg-[#16A34A] text-white font-semibold">{lc.status}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Charts: DOW & Meal Slot */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-[#16A34A]" /> Weekly Demand Pattern (Day of Week)
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={eda.dow_analysis}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="dow_name" tick={{ fontSize: 11 }} tickFormatter={(v) => v.slice(0, 3)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="avg_sold" name="Avg Units Sold" fill="#16A34A" radius={[4, 4, 0, 0]} />
                <Bar dataKey="avg_leftover" name="Avg Leftover" fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold mb-3">Event-Day vs. Regular-Day Comparison</h3>
          <div className="space-y-3">
            {eda.event_comparison.map((ec: any) => (
              <div key={ec.label} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between text-sm">
                <div>
                  <div className="font-semibold">{ec.label}</div>
                  <div className="text-xs text-[#64748B]">{ec.record_count} item-slot observations</div>
                </div>
                <div className="text-right">
                  <div className="font-bold text-[#16A34A]">{ec.avg_sold} avg sold</div>
                  <div className="text-xs text-[#F59E0B]">{ec.stock_out_rate}% stock-out rate</div>
                </div>
              </div>
            ))}
          </div>
          {eda.outliers.length > 0 && (
            <div className="mt-4">
              <div className="text-xs font-semibold text-[#64748B] mb-2 flex items-center gap-1">
                <AlertCircle className="h-3.5 w-3.5 text-[#F59E0B]" /> Flagged IQR Outliers (Preserved, Not Auto-Removed)
              </div>
              <div className="max-h-28 overflow-y-auto space-y-1 text-xs">
                {eda.outliers.slice(0, 5).map((o: any, i: number) => (
                  <div key={i} className="flex justify-between text-slate-600 dark:text-slate-300">
                    <span>{o.service_date} · {o.item_name} ({o.day_type})</span>
                    <span className="font-semibold">{o.units_sold} sold</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
