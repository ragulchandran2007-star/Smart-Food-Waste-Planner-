import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Utensils,
  PackageCheck,
  ShoppingBag,
  Trash2,
  AlertTriangle,
  TrendingDown,
  Calendar,
  ArrowRight,
  Info,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { api } from "../services/api";

export const DashboardPage: React.FC = () => {
  const [rangeKey, setRangeKey] = useState("30d");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async (rk = rangeKey) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getDashboard(
        rk,
        rk === "custom" ? customStart : undefined,
        rk === "custom" ? customEnd : undefined
      );
      setData(res);
    } catch (e: any) {
      setError(e.message || "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (rangeKey !== "custom") {
      load(rangeKey);
    }
  }, [rangeKey]);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="h-28 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
          ))}
        </div>
        <div className="h-80 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 animate-pulse" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-red-800">
        <div className="font-semibold">Error loading dashboard</div>
        <div className="text-sm mt-1">{error}</div>
      </div>
    );
  }

  if (!data?.has_data) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-300 bg-white dark:bg-slate-900 p-12 text-center">
        <Utensils className="h-10 w-10 text-[#16A34A] mx-auto mb-3" />
        <h2 className="text-lg font-semibold">No Canteen Service Records Yet</h2>
        <p className="text-sm text-[#64748B] mt-1 max-w-md mx-auto">
          Import daily sales CSV logs or add food items and daily service records to populate your real-time analytics.
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <Link to="/daily-records" className="px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium">
            Import or Enter Daily Records
          </Link>
        </div>
      </div>
    );
  }

  const k = data.kpis;
  const kpiCards = [
    { label: "Total Food Items", value: k.total_food_items, sub: `${k.active_food_items} active`, icon: Utensils, accent: "text-[#101828] dark:text-white" },
    { label: "Total Units Prepared", value: k.total_units_prepared.toLocaleString(), sub: "Reconciled ledger", icon: PackageCheck, accent: "text-[#059669]" },
    { label: "Total Units Sold", value: k.total_units_sold.toLocaleString(), sub: "Observed sales", icon: ShoppingBag, accent: "text-[#16A34A]" },
    { label: "Total Leftover Units", value: k.total_leftover_units.toLocaleString(), sub: "Unsold surplus", icon: Trash2, accent: "text-[#F59E0B]" },
    { label: "Food Waste Cost", value: `₹${k.food_waste_cost.toLocaleString()}`, sub: "Prep + disposal cost", icon: TrendingDown, accent: "text-[#DC2626]" },
    { label: "Est. Lost-Sales Cost", value: `₹${k.estimated_lost_sales_cost.toLocaleString()}`, sub: `${k.stock_out_count} censored stock-outs`, icon: AlertTriangle, accent: "text-[#F59E0B]" },
  ];

  return (
    <div className="space-y-6">
      {/* Date Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800 shadow-xs">
        <div className="flex items-center gap-2 text-xs text-[#64748B]">
          <Info className="h-4 w-4 text-[#16A34A]" />
          <span>
            Window: <strong className="text-[#1E293B] dark:text-slate-200">{data.date_window?.start}</strong> to{" "}
            <strong className="text-[#1E293B] dark:text-slate-200">{data.date_window?.end}</strong> (all metrics from live DB)
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {[
            { key: "today", label: "Today" },
            { key: "7d", label: "Last 7 Days" },
            { key: "30d", label: "Last 30 Days" },
            { key: "90d", label: "Last 90 Days" },
            { key: "custom", label: "Custom" },
          ].map((btn) => (
            <button
              key={btn.key}
              onClick={() => setRangeKey(btn.key)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                rangeKey === btn.key
                  ? "bg-[#101828] text-white"
                  : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 hover:bg-slate-200"
              }`}
            >
              {btn.label}
            </button>
          ))}
          {rangeKey === "custom" && (
            <div className="flex items-center gap-1.5">
              <input
                type="date"
                value={customStart}
                onChange={(e) => setCustomStart(e.target.value)}
                className="px-2 py-1 rounded border border-slate-300 text-xs"
              />
              <input
                type="date"
                value={customEnd}
                onChange={(e) => setCustomEnd(e.target.value)}
                className="px-2 py-1 rounded border border-slate-300 text-xs"
              />
              <button
                onClick={() => load("custom")}
                className="px-2.5 py-1 rounded bg-[#16A34A] text-white text-xs font-medium"
              >
                Apply
              </button>
            </div>
          )}
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpiCards.map((c) => {
          const Icon = c.icon;
          return (
            <div
              key={c.label}
              className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-4 shadow-xs"
            >
              <div className="flex items-center justify-between text-xs font-medium text-[#64748B]">
                <span>{c.label}</span>
                <Icon className="h-4 w-4 text-slate-400" />
              </div>
              <div className={`text-2xl font-bold mt-2 ${c.accent}`}>{c.value}</div>
              <div className="text-[11px] text-[#64748B] mt-1">{c.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-sm font-semibold">Prepared vs. Sold & Leftover Trend</h3>
              <p className="text-xs text-[#64748B]">Daily units prepared, sold, and surplus waste</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="prepared" name="Prepared" stroke="#101828" fill="#101828" fillOpacity={0.08} />
                <Area type="monotone" dataKey="sold" name="Sold" stroke="#16A34A" fill="#16A34A" fillOpacity={0.18} />
                <Area type="monotone" dataKey="leftover" name="Leftover" stroke="#F59E0B" fill="#F59E0B" fillOpacity={0.25} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
          <div className="mb-4">
            <h3 className="text-sm font-semibold">Food Waste Cost Trend (₹)</h3>
            <p className="text-xs text-[#64748B]">Daily financial loss from unsold perishable items</p>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="waste_cost" name="Waste Cost (₹)" fill="#DC2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Popular & Highest Wastage Items */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
          <h3 className="text-sm font-semibold mb-3">Most Popular Food Items</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-[#64748B] border-b border-slate-200 dark:border-slate-800">
                  <th className="pb-2">Item</th>
                  <th className="pb-2">Slot</th>
                  <th className="pb-2 text-right">Sold</th>
                  <th className="pb-2 text-right">Stock-Outs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.popular_items.map((it: any) => (
                  <tr key={it.item_id}>
                    <td className="py-2.5 font-medium">{it.item_name}</td>
                    <td className="py-2.5 text-xs text-[#64748B]">{it.meal_slot}</td>
                    <td className="py-2.5 text-right font-semibold text-[#16A34A]">{it.sold}</td>
                    <td className="py-2.5 text-right">
                      {it.stock_out_days > 0 ? (
                        <span className="px-2 py-0.5 rounded-full text-xs bg-amber-100 text-amber-800 font-medium">
                          {it.stock_out_days}d
                        </span>
                      ) : (
                        <span className="text-xs text-slate-400">0d</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
          <h3 className="text-sm font-semibold mb-3">Highest Wastage Items</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-[#64748B] border-b border-slate-200 dark:border-slate-800">
                  <th className="pb-2">Item</th>
                  <th className="pb-2 text-right">Leftover Units</th>
                  <th className="pb-2 text-right">Waste Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {data.highest_wastage_items.map((it: any) => (
                  <tr key={it.item_id}>
                    <td className="py-2.5 font-medium">{it.item_name}</td>
                    <td className="py-2.5 text-right text-[#F59E0B] font-medium">{it.leftover}</td>
                    <td className="py-2.5 text-right font-semibold text-[#DC2626]">₹{it.waste_cost.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Bottom 3-Column Alerts, Events, Activities */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Recent Stock-Out Alerts (Censored)</h3>
            <Link to="/forecast" className="text-xs text-[#16A34A] hover:underline flex items-center gap-1">
              Forecast <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="space-y-2.5">
            {data.stock_out_alerts.slice(0, 5).map((a: any, idx: number) => (
              <div key={idx} className="p-2.5 rounded-lg bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200/70 text-xs">
                <div className="flex justify-between font-semibold text-amber-900 dark:text-amber-200">
                  <span>{a.item_name}</span>
                  <span>{a.service_date}</span>
                </div>
                <div className="text-amber-800 dark:text-amber-300 mt-0.5">
                  Sold out {a.units_sold} units at {a.stock_out_time} — true demand censored.
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Upcoming Events</h3>
            <Link to="/events" className="text-xs text-[#16A34A] hover:underline flex items-center gap-1">
              Calendar <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          {data.upcoming_events.length === 0 ? (
            <p className="text-xs text-[#64748B]">No upcoming planned events.</p>
          ) : (
            <div className="space-y-2.5">
              {data.upcoming_events.map((ev: any) => (
                <div key={ev.id} className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 text-xs flex items-center justify-between">
                  <div>
                    <div className="font-semibold flex items-center gap-1.5">
                      <Calendar className="h-3.5 w-3.5 text-[#16A34A]" />
                      {ev.title}
                    </div>
                    <div className="text-[#64748B] mt-0.5">
                      {ev.event_date} · {ev.event_type}
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-medium">
                    +{ev.expected_impact_pct}%
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 shadow-xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Recent Manager Activities</h3>
            <Link to="/planner" className="text-xs text-[#16A34A] hover:underline flex items-center gap-1">
              Planner <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="space-y-2.5">
            {data.recent_activities.slice(0, 5).map((act: any) => (
              <div key={act.id} className="text-xs border-l-2 border-[#16A34A] pl-2.5 py-0.5">
                <div className="font-semibold">{act.action}</div>
                <div className="text-[#64748B] line-clamp-2">{act.details}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
