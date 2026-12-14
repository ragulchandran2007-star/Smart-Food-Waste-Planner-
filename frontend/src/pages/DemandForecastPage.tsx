import React, { useEffect, useState } from "react";
import { AlertTriangle, Sparkles } from "lucide-react";
import {
  ResponsiveContainer,
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { api, getNextServiceDate } from "../services/api";
import type { PredictionItem } from "../types";
import { useToast } from "../components/ToastContext";
import { useAuth } from "../components/AuthContext";
import { AssumptionsBadge } from "../components/AssumptionsBadge";
import { Badge, Card, EmptyState, PageIntro, SkeletonRows } from "../components/ui";

export const DemandForecastPage: React.FC = () => {
  const [targetDate, setTargetDate] = useState<string>(() => getNextServiceDate());
  const [mealSlot, setMealSlot] = useState("");
  const [preds, setPreds] = useState<PredictionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const { addToast } = useToast();
  const { isManager } = useAuth();

  const runForecast = async () => {
    if (!isManager) {
      addToast("Sign in as a Manager to generate new forecasts.", "warning");
      return;
    }
    setRunning(true);
    try {
      const res = await api.generateForecast({ target_date: targetDate, meal_slot: mealSlot || undefined });
      setPreds(res);
      addToast(`Generated ${res.length} demand forecasts for ${targetDate}`);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Forecast failed", "error");
    } finally {
      setRunning(false);
    }
  };

  useEffect(() => {
    setLoading(true);
    api
      .listForecasts(targetDate)
      .then(setPreds)
      .catch(() => setPreds([]))
      .finally(() => setLoading(false));
  }, [targetDate]);

  const chartData = preds.map((p) => ({
    name: p.item_name.split(" ").slice(0, 2).join(" "),
    forecast: p.predicted_demand,
    lower: p.lower_bound,
    upper: p.upper_bound,
  }));

  return (
    <div className="space-y-6 pb-16 lg:pb-0">
      <PageIntro
        title="Meal Forecast"
        description="See how many plates of each dish are expected to sell on your chosen date, along with the low-to-high range."
        tip="Pick a date & click Generate Forecast"
      />
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label className="block text-[11px] text-[#64748B] font-medium">Target Service Date</label>
            <input
              type="date"
              value={targetDate}
              onChange={(e) => setTargetDate(e.target.value)}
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
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <AssumptionsBadge />
          <button
            onClick={runForecast}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-medium disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {running ? "Forecasting..." : "Generate Forecast"}
          </button>
        </div>
      </Card>

      {loading ? (
        <SkeletonRows rows={4} />
      ) : preds.length === 0 ? (
        <EmptyState
          title={`No Forecasts Cached for ${targetDate}`}
          description="Click 'Generate Forecast' (as Manager) to calculate demand forecasts, 80% likely demand ranges, and sell-out adjustments."
          actionLabel="Generate Forecast"
          onAction={runForecast}
        />
      ) : (
        <>
          <Card className="p-5">
            <h3 className="text-sm font-semibold mb-4">Item-Wise Demand Forecast &amp; 80% Likely Demand Range ({targetDate})</h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="forecast" name="Point Forecast" fill="#16A34A" radius={[4, 4, 0, 0]} />
                  <Line type="monotone" dataKey="upper" name="Upper Bound (90th)" stroke="#059669" strokeDasharray="4 4" />
                  <Line type="monotone" dataKey="lower" name="Lower Bound (10th)" stroke="#F59E0B" strokeDasharray="4 4" />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                  <tr>
                    <th className="px-4 py-3 text-left">Food Item</th>
                    <th className="px-4 py-3 text-left">Slot</th>
                    <th className="px-4 py-3 text-right">Point Forecast</th>
                    <th className="px-4 py-3 text-right">80% Interval</th>
                    <th className="px-4 py-3 text-left">Event Active</th>
                    <th className="px-4 py-3 text-left">Sell-Out Adjustment</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {preds.map((p) => (
                    <tr key={p.id}>
                      <td className="px-4 py-3">
                        <div className="font-semibold">{p.item_name}</div>
                        <div className="text-xs text-[#64748B]">{p.item_code}</div>
                      </td>
                      <td className="px-4 py-3">{p.meal_slot}</td>
                      <td className="px-4 py-3 text-right font-bold">{p.predicted_demand}</td>
                      <td className="px-4 py-3 text-right font-mono text-xs text-[#64748B]">
                        [{p.lower_bound}, {p.upper_bound}]
                      </td>
                      <td className="px-4 py-3">
                        <Badge variant={p.event_flag_used ? "emerald" : "slate"}>
                          {p.event_flag_used ? "Event Active" : "Normal"}
                        </Badge>
                      </td>
                      <td className="px-4 py-3">
                        {p.censoring_warning ? (
                          <div className="inline-flex items-start gap-1.5 text-xs text-amber-900 dark:text-amber-200 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-lg px-2.5 py-1.5 max-w-md">
                            <AlertTriangle className="h-3.5 w-3.5 text-[#F59E0B] shrink-0 mt-0.5" />
                            <span>{p.censoring_note}</span>
                          </div>
                        ) : (
                          <span className="text-xs text-[#16A34A]">Uncensored history</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
};
