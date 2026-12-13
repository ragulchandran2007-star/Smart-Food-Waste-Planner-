import React, { useEffect, useState } from "react";
import { Sliders, Info } from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";
import { api } from "../services/api";
import { PolicySimulation } from "../types";
import { useToast } from "../components/ToastContext";

export const CostSimulatorPage: React.FC = () => {
  const [shortagePenalty, setShortagePenalty] = useState(25);
  const [disposalCost, setDisposalCost] = useState(3);
  const [horizonDays, setHorizonDays] = useState(30);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const { addToast } = useToast();

  const runSim = async (penalty = shortagePenalty) => {
    setLoading(true);
    try {
      const res = await api.runSimulation({
        shortage_penalty_per_unit: penalty,
        waste_disposal_cost_per_unit: disposalCost,
        horizon_days: horizonDays,
      });
      setResult(res);
    } catch (e: any) {
      addToast(e.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSim(25);
  }, []);

  const policies: PolicySimulation[] = result?.policies || [];

  return (
    <div className="space-y-6">
      {/* Interactive Penalty Controls (AT-03) */}
      <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Sliders className="h-4 w-4 text-[#16A34A]" /> Three-Policy Cost & Trade-Off Simulator
            </h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Adjust the shortage penalty to observe immediate impact on optimal preparation quantities, waste cost, and lost-sales cost (AT-03 & CP-5).
            </p>
          </div>
          <button
            onClick={() => runSim(shortagePenalty)}
            disabled={loading}
            className="px-4 py-2 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-sm font-medium"
          >
            {loading ? "Simulating..." : "Run Simulation"}
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-5 pt-2">
          <div>
            <div className="flex justify-between text-xs font-medium mb-1">
              <span>Shortage Penalty (₹ / unit)</span>
              <span className="font-bold text-[#16A34A]">₹{shortagePenalty}</span>
            </div>
            <input
              type="range"
              min="0"
              max="120"
              step="5"
              value={shortagePenalty}
              onChange={(e) => {
                const v = Number(e.target.value);
                setShortagePenalty(v);
                runSim(v);
              }}
              className="w-full accent-[#16A34A]"
            />
            <div className="flex justify-between text-[11px] text-[#64748B]">
              <span>₹0 (Waste-focused)</span>
              <span>₹120 (Zero-stockout)</span>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Waste Disposal Cost (₹ / unit)</label>
            <input
              type="number"
              min="0"
              max="50"
              value={disposalCost}
              onChange={(e) => setDisposalCost(Number(e.target.value))}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Backtest Horizon (Days)</label>
            <select
              value={horizonDays}
              onChange={(e) => setHorizonDays(Number(e.target.value))}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value={14}>Last 14 Days</option>
              <option value={30}>Last 30 Days</option>
              <option value={56}>Full 56 Days</option>
            </select>
          </div>
        </div>
      </div>

      {/* Counterfactual Label */}
      <div className="rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 p-3.5 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2">
        <Info className="h-4 w-4 shrink-0 mt-0.5" />
        <span>
          <strong>Simulation Disclosure (NFR-02):</strong> Values below are counterfactual policy simulations over {result?.records_evaluated || 0} historical item-slot records ({horizonDays}-day horizon), clearly separated from raw historical preparation logs.
        </span>
      </div>

      {/* 3 Policy Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        {policies.map((p) => (
          <div
            key={p.policy_name}
            className={`bg-white dark:bg-slate-900 rounded-xl border p-5 shadow-xs ${
              p.policy_name === "Balanced" ? "border-[#16A34A] ring-1 ring-[#16A34A]/20" : "border-slate-200 dark:border-slate-800"
            }`}
          >
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold">{p.policy_name} Policy</h3>
              <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 font-medium">
                Target SL: {Math.round(p.service_level_target * 100)}%
              </span>
            </div>
            <div className="text-2xl font-bold text-[#101828] dark:text-white mt-3">
              ₹{p.total_expected_cost.toLocaleString()}
            </div>
            <div className="text-xs text-[#64748B]">Total Expected Cost ({p.horizon_days}d)</div>

            <div className="mt-4 space-y-1.5 text-xs border-t border-slate-100 dark:border-slate-800 pt-3">
              <div className="flex justify-between"><span>Units Prepared:</span><strong>{p.total_prepared.toLocaleString()}</strong></div>
              <div className="flex justify-between"><span>Units Sold / Served:</span><strong className="text-[#16A34A]">{p.total_sold.toLocaleString()}</strong></div>
              <div className="flex justify-between"><span>Leftover Units:</span><strong className="text-[#F59E0B]">{p.total_leftover.toLocaleString()}</strong></div>
              <div className="flex justify-between"><span>Est. Wastage Cost:</span><strong className="text-[#DC2626]">₹{p.estimated_waste_cost.toLocaleString()}</strong></div>
              <div className="flex justify-between"><span>Est. Lost-Sales Cost:</span><strong className="text-[#F59E0B]">₹{p.estimated_lost_sales_cost.toLocaleString()}</strong></div>
              <div className="flex justify-between"><span>Stock-Out Frequency:</span><strong>{p.stock_out_frequency_pct}% ({p.stock_out_events}x)</strong></div>
            </div>
          </div>
        ))}
      </div>

      {/* Trade-Off Chart */}
      {policies.length > 0 && (
        <div className="bg-white dark:bg-slate-900 p-5 rounded-xl border border-slate-200 dark:border-slate-800">
          <h3 className="text-sm font-semibold mb-4">Waste Cost vs. Lost-Sales Cost Trade-Off</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={policies}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="policy_name" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar dataKey="estimated_waste_cost" name="Food Waste Cost (₹)" fill="#DC2626" radius={[4, 4, 0, 0]} />
                <Bar dataKey="estimated_lost_sales_cost" name="Lost-Sales Cost (₹)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};
