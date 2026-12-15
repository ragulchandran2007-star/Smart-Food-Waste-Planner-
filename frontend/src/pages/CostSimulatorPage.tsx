import React, { useEffect, useState } from "react";
import { Sliders, ArrowUpRight, ArrowDownRight } from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { api } from "../services/api";
import type { PolicySimulation, SensitivityCurveResponse, SimulationResponse } from "../types";
import { useToast } from "../components/ToastContext";
import { useAuth } from "../components/AuthContext";
import { AssumptionsBadge } from "../components/AssumptionsBadge";
import { Badge, Card, PageIntro, SkeletonRows } from "../components/ui";

export const CostSimulatorPage: React.FC = () => {
  const [shortagePenalty, setShortagePenalty] = useState(25);
  const [disposalCost, setDisposalCost] = useState(3);
  const [horizonDays, setHorizonDays] = useState(30);
  const [result, setResult] = useState<SimulationResponse | null>(null);
  const [sensitivity, setSensitivity] = useState<SensitivityCurveResponse | null>(null);
  const [baselineCost, setBaselineCost] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const { addToast } = useToast();
  const { isManager } = useAuth();

  const loadSensitivity = async (disposal = disposalCost, horizon = horizonDays) => {
    try {
      const sens = await api.getSensitivityCurve(25, disposal, horizon);
      setSensitivity(sens);
    } catch {
      // non-fatal
    }
  };

  const runSim = async (penalty = shortagePenalty, disposal = disposalCost, horizon = horizonDays) => {
    setLoading(true);
    try {
      if (isManager) {
        const res = await api.runSimulation({
          shortage_penalty_per_unit: penalty,
          waste_disposal_cost_per_unit: disposal,
          horizon_days: horizon,
        });
        setResult(res);
        const bal = res.policies.find((p) => p.policy_name === "Balanced");
        if (baselineCost === null && bal) {
          setBaselineCost(bal.total_expected_cost);
        }
      }
      await loadSensitivity(disposal, horizon);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Simulation failed", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSim(25, 3, 30);
  }, [isManager]);

  const policies: PolicySimulation[] = result?.policies || [];
  const balanced = policies.find((p) => p.policy_name === "Balanced");
  const costDelta = balanced && baselineCost !== null ? balanced.total_expected_cost - baselineCost : 0;

  return (
    <div className="space-y-6 pb-16 lg:pb-0">
      <PageIntro
        title="Policy Simulator"
        description="Move the sliders below to compare Conservative (less waste), Balanced (best overall cost), and High-Demand (fewer sell-outs)."
        tip="Try changing Shortage Penalty"
      />
      {/* Live What-If Controls */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold flex items-center gap-2">
              <Sliders className="h-4 w-4 text-[#16A34A]" /> What-If Cost &amp; Policy Simulator
            </h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Vary shortage penalty and disposal cost to see immediate prep quantity shifts, like-for-like total costs, and per-item break-even penalties.
            </p>
          </div>
          <AssumptionsBadge shortagePenalty={shortagePenalty} disposalCost={disposalCost} horizonDays={horizonDays} />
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
              aria-label="Shortage penalty slider"
              onChange={(e) => {
                const v = Number(e.target.value);
                setShortagePenalty(v);
                runSim(v, disposalCost, horizonDays);
              }}
              className="w-full accent-[#16A34A]"
            />
            <div className="flex justify-between text-[11px] text-[#64748B]">
              <span>₹0 (Waste-focused)</span>
              <span>₹120 (Minimize stock-outs)</span>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Waste Disposal Cost (₹ / unit)</label>
            <input
              type="number"
              min="0"
              max="50"
              step="any"
              value={disposalCost}
              onChange={(e) => {
                const raw = e.target.value;
                setDisposalCost(raw as unknown as number);
                if (raw !== "" && !Number.isNaN(Number(raw))) {
                  runSim(shortagePenalty, Number(raw), horizonDays);
                }
              }}
              onBlur={() => {
                if (String(disposalCost).trim() === "" || Number.isNaN(Number(disposalCost))) {
                  setDisposalCost(3);
                  runSim(shortagePenalty, 3, horizonDays);
                }
              }}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-medium mb-1">Backtest Horizon (Days)</label>
            <select
              value={horizonDays}
              onChange={(e) => {
                const h = Number(e.target.value);
                setHorizonDays(h);
                runSim(shortagePenalty, disposalCost, h);
              }}
              className="w-full px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
            >
              <option value={14}>Last 14 Days</option>
              <option value={30}>Last 30 Days</option>
              <option value={56}>Full 56 Days</option>
            </select>
          </div>
        </div>
      </Card>

      {!isManager && (
        <div className="rounded-xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 p-3.5 text-xs text-amber-900 dark:text-amber-200">
          Viewing read-only sensitivity curve. Sign in as <strong>Demo Manager</strong> (top bar) to run interactive 3-policy simulations.
        </div>
      )}

      {loading && !sensitivity ? (
        <SkeletonRows rows={3} />
      ) : (
        <>
          {policies.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
              {policies.map((p) => (
                <Card
                  key={p.policy_name}
                  className={`p-5 ${
                    p.policy_name === "Balanced" ? "border-[#16A34A] ring-1 ring-[#16A34A]/20" : ""
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <h3 className="text-base font-bold">{p.policy_name} Policy</h3>
                    <Badge variant={p.policy_name === "Balanced" ? "emerald" : "slate"}>
                      SL {Math.round(p.service_level_target * 100)}%
                    </Badge>
                  </div>
                  <div className="flex items-baseline gap-2 mt-3">
                    <div className="text-2xl font-bold">₹{p.total_expected_cost.toLocaleString()}</div>
                    {p.policy_name === "Balanced" && costDelta !== 0 && (
                      <span
                        className={`inline-flex items-center text-xs font-semibold ${
                          costDelta > 0 ? "text-[#DC2626]" : "text-[#16A34A]"
                        }`}
                      >
                        {costDelta > 0 ? <ArrowUpRight className="h-3.5 w-3.5" /> : <ArrowDownRight className="h-3.5 w-3.5" />}
                        {costDelta > 0 ? "+" : ""}₹{Math.round(costDelta).toLocaleString()}
                      </span>
                    )}
                  </div>
                  <div className="text-xs text-[#64748B]">Counterfactual Expected Cost ({p.horizon_days}d)</div>

                  <div className="mt-4 space-y-1.5 text-xs border-t border-slate-100 dark:border-slate-800 pt-3">
                    <div className="flex justify-between"><span>Units Prepared:</span><strong>{p.total_prepared.toLocaleString()}</strong></div>
                    <div className="flex justify-between"><span>Units Served:</span><strong className="text-[#16A34A]">{p.total_sold.toLocaleString()}</strong></div>
                    <div className="flex justify-between"><span>Leftover Units:</span><strong className="text-[#D97706]">{p.total_leftover.toLocaleString()}</strong></div>
                    <div className="flex justify-between"><span>Est. Wastage Cost:</span><strong className="text-[#DC2626]">₹{p.estimated_waste_cost.toLocaleString()}</strong></div>
                    <div className="flex justify-between"><span>Est. Lost-Sales Cost:</span><strong className="text-[#D97706]">₹{p.estimated_lost_sales_cost.toLocaleString()}</strong></div>
                    <div className="flex justify-between"><span>Stock-Out Freq:</span><strong>{p.stock_out_frequency_pct}%</strong></div>
                  </div>
                </Card>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {policies.length > 0 && (
              <Card className="p-5">
                <h3 className="text-sm font-semibold mb-4">Waste vs. Lost-Sales Cost Trade-Off</h3>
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
              </Card>
            )}

            {sensitivity && (
              <Card className="p-5">
                <h3 className="text-sm font-semibold mb-1">Like-for-Like Penalty Sensitivity (₹0–₹100)</h3>
                <p className="text-xs text-[#64748B] mb-4">
                  Monotonicity check: prepared units vs. total cost evaluated under fixed ₹{sensitivity.eval_penalty_per_unit}/unit matrix.
                </p>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={sensitivity.curve}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                      <XAxis dataKey="decision_penalty" tickFormatter={(v) => `₹${v}`} />
                      <YAxis yAxisId="left" />
                      <YAxis yAxisId="right" orientation="right" />
                      <Tooltip />
                      <Legend />
                      <Line yAxisId="left" type="monotone" dataKey="total_prepared" name="Units Prepared" stroke="#16A34A" strokeWidth={2} />
                      <Line yAxisId="right" type="monotone" dataKey="like_for_like_total_cost" name="Like-for-Like Total Cost (₹)" stroke="#0F172A" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            )}
          </div>

          {sensitivity && (
            <Card className="overflow-hidden">
              <div className="p-4 border-b border-slate-200 dark:border-slate-800">
                <h3 className="text-sm font-semibold">Per-Item Break-Even Shortage Penalty (72% Service Level)</h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                    <tr>
                      <th className="px-4 py-2.5 text-left">Item</th>
                      <th className="px-4 py-2.5 text-right">Sell Price</th>
                      <th className="px-4 py-2.5 text-right">Prep Cost</th>
                      <th className="px-4 py-2.5 text-right">Break-Even Penalty (p*)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {sensitivity.break_even_penalties.map((b) => (
                      <tr key={b.item_code}>
                        <td className="px-4 py-2.5 font-medium">{b.item_name}</td>
                        <td className="px-4 py-2.5 text-right">₹{b.selling_price}</td>
                        <td className="px-4 py-2.5 text-right">₹{b.preparation_cost}</td>
                        <td className="px-4 py-2.5 text-right font-bold text-[#16A34A]">₹{b.break_even_penalty_72pct}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
