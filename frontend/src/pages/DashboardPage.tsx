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
import type { DashboardSummary } from "../types";
import { Badge, Card, EmptyState, ErrorState, PageIntro, SkeletonRows } from "../components/ui";

export const DashboardPage: React.FC = () => {
  const [rangeKey, setRangeKey] = useState("30d");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [seeding, setSeeding] = useState(false);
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
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (rangeKey !== "custom") {
      load(rangeKey);
    }
  }, [rangeKey]);

  const handleLoadSample = async () => {
    setSeeding(true);
    try {
      await api.loadSampleData();
      await load(rangeKey);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load sample dataset");
    } finally {
      setSeeding(false);
    }
  };

  if (loading) return <SkeletonRows rows={5} />;
  if (error) return <ErrorState message={error} onRetry={() => load(rangeKey)} />;

  if (!data?.has_data) {
    return (
      <EmptyState
        title="No Canteen Service Records Yet"
        description="Load our 56-day sample dataset (8 menu items, daily sales, events, and trained forecast model) to explore the planner, or import your own CSV."
        actionLabel={seeding ? "Loading Sample Dataset..." : "Load Sample Dataset"}
        onAction={handleLoadSample}
      />
    );
  }

  const k = data.kpis;
  const kpiCards = [
    { label: "Total Food Items", value: k.total_food_items, sub: `${k.active_food_items ?? k.total_food_items} active`, icon: Utensils, accent: "text-[#0F172A] dark:text-white" },
    { label: "Total Units Prepared", value: k.total_units_prepared.toLocaleString(), sub: "Checked daily totals", icon: PackageCheck, accent: "text-[#059669]" },
    { label: "Total Units Sold", value: k.total_units_sold.toLocaleString(), sub: "All recorded sales", icon: ShoppingBag, accent: "text-[#16A34A]" },
    { label: "Total Leftover Units", value: k.total_leftover_units.toLocaleString(), sub: "Unsold food", icon: Trash2, accent: "text-[#D97706]" },
    { label: "Food Waste Cost", value: `₹${k.food_waste_cost.toLocaleString()}`, sub: "Cooking + ₹3/unit disposal", icon: TrendingDown, accent: "text-[#DC2626]" },
    { label: "Est. Lost-Sales Cost", value: `₹${k.estimated_lost_sales_cost.toLocaleString()}`, sub: `${k.stock_out_count} early sell-outs`, icon: AlertTriangle, accent: "text-[#D97706]" },
  ];

  return (
    <div className="space-y-6 pb-16 lg:pb-0">
      <PageIntro
        title="Kitchen Overview"
        description="See how many plates were cooked, sold, and left over, plus your waste and missed-sales costs."
        tip="Pick a date range below"
      />
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <Badge variant="amber">Sample (Synthetic) + Observed Data</Badge>
          <span className="text-xs text-[#64748B]">
            Window: <strong>{data.date_window?.start}</strong> to <strong>{data.date_window?.end}</strong>
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {[
            { key: "today", label: "Today" },
            { key: "7d", label: "7D" },
            { key: "30d", label: "30D" },
            { key: "90d", label: "90D" },
            { key: "custom", label: "Custom" },
          ].map((btn) => (
            <button
              key={btn.key}
              onClick={() => setRangeKey(btn.key)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                rangeKey === btn.key
                  ? "bg-[#0F172A] text-white dark:bg-[#16A34A]"
                  : "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300"
              }`}
            >
              {btn.label}
            </button>
          ))}
          {rangeKey === "custom" && (
            <div className="flex items-center gap-1.5">
              <input type="date" value={customStart} onChange={(e) => setCustomStart(e.target.value)} className="px-2 py-1 rounded border text-xs" />
              <input type="date" value={customEnd} onChange={(e) => setCustomEnd(e.target.value)} className="px-2 py-1 rounded border text-xs" />
              <button onClick={() => load("custom")} className="px-2.5 py-1 rounded bg-[#16A34A] text-white text-xs font-medium">
                Apply
              </button>
            </div>
          )}
        </div>
      </Card>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpiCards.map((c) => {
          const Icon = c.icon;
          return (
            <Card key={c.label} className="p-4">
              <div className="flex items-center justify-between text-xs font-medium text-[#64748B]">
                <span>{c.label}</span>
                <Icon className="h-4 w-4 text-slate-400" />
              </div>
              <div className={`text-2xl font-bold mt-2 ${c.accent}`}>{c.value}</div>
              <div className="text-[11px] text-[#64748B] mt-1">{c.sub}</div>
            </Card>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-1">Prepared vs. Sold & Leftover Trend</h3>
          <p className="text-xs text-[#64748B] mb-4">Daily units prepared, sold, and surplus waste</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => String(v).slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Area type="monotone" dataKey="prepared" name="Prepared" stroke="#0F172A" fill="#0F172A" fillOpacity={0.08} />
                <Area type="monotone" dataKey="sold" name="Sold" stroke="#16A34A" fill="#16A34A" fillOpacity={0.18} />
                <Area type="monotone" dataKey="leftover" name="Leftover" stroke="#F59E0B" fill="#F59E0B" fillOpacity={0.25} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <h3 className="text-sm font-semibold mb-1">Food Waste Cost Trend (₹)</h3>
          <p className="text-xs text-[#64748B] mb-4">Daily financial loss from unsold perishable items</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.daily_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => String(v).slice(5)} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="waste_cost" name="Waste Cost (₹)" fill="#DC2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Recent Stock-Out Alerts</h3>
            <Link to="/forecast" className="text-xs text-[#16A34A] hover:underline flex items-center gap-1">
              Forecast <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="space-y-2.5">
            {data.stock_out_alerts.slice(0, 4).map((a, idx) => (
              <div key={idx} className="p-2.5 rounded-lg bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200/70 text-xs">
                <div className="flex justify-between font-semibold">
                  <span>{a.item_name}</span>
                  <span>{a.service_date}</span>
                </div>
                <div className="text-[#64748B] mt-0.5">Sold out {a.units_sold} at {a.stock_out_time} (censored).</div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Upcoming Events</h3>
            <Link to="/events" className="text-xs text-[#16A34A] hover:underline flex items-center gap-1">
              Calendar <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="space-y-2.5">
            {data.upcoming_events.length === 0 ? (
              <div className="p-3 rounded-lg border border-dashed border-slate-200 dark:border-slate-800 text-xs text-[#64748B]">
                No upcoming events scheduled yet.{" "}
                <Link to="/events" className="text-[#16A34A] hover:underline font-medium">
                  Add one in Events &amp; Holidays
                </Link>
              </div>
            ) : (
              data.upcoming_events.map((ev) => (
                <div key={ev.id} className="p-2.5 rounded-lg border border-slate-200 dark:border-slate-800 text-xs flex items-center justify-between">
                  <div>
                    <div className="font-semibold flex items-center gap-1.5">
                      <Calendar className="h-3.5 w-3.5 text-[#16A34A]" /> {ev.title}
                    </div>
                    <div className="text-[#64748B] mt-0.5">{ev.event_date} · {ev.event_type}</div>
                  </div>
                  <Badge variant={ev.expected_impact_pct >= 0 ? "emerald" : "amber"}>
                    {ev.expected_impact_pct >= 0 ? "+" : ""}{ev.expected_impact_pct}%
                  </Badge>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold">Recent Manager Activities</h3>
            <Link to="/" className="text-xs text-[#16A34A] hover:underline flex items-center gap-1">
              Prep Sheet <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="space-y-2.5">
            {data.recent_activities.slice(0, 4).map((act) => (
              <div key={act.id} className="text-xs border-l-2 border-[#16A34A] pl-2.5 py-0.5">
                <div className="font-semibold">{act.action}</div>
                <div className="text-[#64748B] line-clamp-2">{act.details}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
