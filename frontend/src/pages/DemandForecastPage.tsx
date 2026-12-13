import React, { useEffect, useState } from "react";
import { AlertTriangle, Sparkles, Info } from "lucide-react";
import { ResponsiveContainer, ComposedChart, Bar, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";
import { api } from "../services/api";
import { PredictionItem } from "../types";
import { useToast } from "../components/ToastContext";

export const DemandForecastPage: React.FC = () => {
  const [targetDate, setTargetDate] = useState("2026-12-08");
  const [mealSlot, setMealSlot] = useState("");
  const [preds, setPreds] = useState<PredictionItem[]>([]);
  const [loading, setLoading] = useState(false);
  const { addToast } = useToast();

  const runForecast = async () => {
    setLoading(true);
    try {
      const res = await api.generateForecast({ target_date: targetDate, meal_slot: mealSlot || undefined });
      setPreds(res);
      addToast(`Generated ${res.length} demand forecasts for ${targetDate}`);
    } catch (e: any) {
      addToast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    api.listForecasts(targetDate).then((res) => {
      if (res.length > 0) setPreds(res);
      else runForecast();
    });
  }, []);

  const chartData = preds.map((p) => ({
    name: p.item_name.split(" ").slice(0, 2).join(" "),
    forecast: p.predicted_demand,
    lower: p.lower_bound,
    upper: p.upper_bound,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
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

        <button
          onClick={runForecast}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-medium disabled:opacity-50"
        >
          <Sparkles className="h-4 w-4" />
          {loading ? "Forecasting..." : "Generate Forecast"}
        </button>
      </div>

      {/* Uncertainty Explanation Banner */}
      <div className="rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800 p-3.5 text-xs text-[#64748B] flex items-start gap-2.5">
        <Info className="h-4 w-4 text-[#16A34A] shrink-0 mt-0.5" />
        <span>
          <strong>Prediction Intervals (80% Conformal Coverage):</strong> Lower and upper bounds reflect empirical validation residual quantiles, not arbitrary confidence percentages. Items with historical early stock-outs display a <strong>Stock-Out Censoring Warning</strong> because observed sales understate true unconstrained demand.
        </span>
      </div>

      {/* Forecast Chart */}
      {preds.length > 0 && (
        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold mb-4">Item-Wise Demand Forecast & 80% Prediction Interval ({targetDate})</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="forecast" name="Point Forecast" fill="#16A34A" radius={[4, 4, 0, 0]} />
                <Line type="monotone" dataKey="upper" name="Upper Bound" stroke="#059669" strokeDasharray="4 4" />
                <Line type="monotone" dataKey="lower" name="Lower Bound" stroke="#F59E0B" strokeDasharray="4 4" />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Forecast Table */}
      <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Food Item</th>
                <th className="px-4 py-3 text-left">Slot</th>
                <th className="px-4 py-3 text-right">Point Forecast</th>
                <th className="px-4 py-3 text-right">Lower Bound</th>
                <th className="px-4 py-3 text-right">Upper Bound</th>
                <th className="px-4 py-3 text-left">Event Active</th>
                <th className="px-4 py-3 text-left">Stock-Out Censoring Status (AT-01)</th>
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
                  <td className="px-4 py-3 text-right font-bold text-[#101828] dark:text-white">{p.predicted_demand}</td>
                  <td className="px-4 py-3 text-right text-[#64748B]">{p.lower_bound}</td>
                  <td className="px-4 py-3 text-right text-[#64748B]">{p.upper_bound}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs ${p.event_flag_used ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
                      {p.event_flag_used ? "Event Active" : "Normal"}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    {p.censoring_warning ? (
                      <div className="inline-flex items-start gap-1.5 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5 max-w-md">
                        <AlertTriangle className="h-3.5 w-3.5 text-[#F59E0B] shrink-0 mt-0.5" />
                        <span>{p.censoring_note}</span>
                      </div>
                    ) : (
                      <span className="text-xs text-emerald-700">Normal uncensored history</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
