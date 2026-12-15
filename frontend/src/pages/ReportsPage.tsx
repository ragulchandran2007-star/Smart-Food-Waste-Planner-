import React, { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { api, downloadAuthenticatedFile } from "../services/api";
import type { ReportTableResponse } from "../types";
import { useToast } from "../components/ToastContext";
import { Card, PageIntro } from "../components/ui";

const REPORT_TYPES = [
  { key: "wastage", label: "Food Wastage Report" },
  { key: "lost_sales", label: "Lost-Sales & Stock-Out Report" },
  { key: "daily_sales", label: "Daily Sales Report" },
  { key: "weekly_sales", label: "Weekly Sales Report" },
  { key: "monthly_sales", label: "Monthly Sales Report" },
  { key: "item_demand", label: "Item-Wise Demand Report" },
  { key: "forecast_accuracy", label: "Forecast Accuracy Report" },
  { key: "model_comparison", label: "Model Comparison Report" },
  { key: "preparation_recommendations", label: "Preparation Recommendations" },
  { key: "manager_overrides", label: "Manager Override History" },
  { key: "cost_simulation", label: "Cost Simulation Report" },
  { key: "data_quality", label: "Data-Quality & Reconciliation" },
];

export const ReportsPage: React.FC = () => {
  const [reportType, setReportType] = useState("wastage");
  const [mealSlot, setMealSlot] = useState("");
  const [report, setReport] = useState<ReportTableResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const { addToast } = useToast();

  const load = async () => {
    setLoading(true);
    try {
      setReport(await api.getReportJson(reportType, mealSlot || undefined));
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to load report", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [reportType, mealSlot]);

  const exportUrl = (fmt: "csv" | "pdf") => {
    const sp = new URLSearchParams({ report_type: reportType, export_format: fmt });
    if (mealSlot) sp.set("meal_slot", mealSlot);
    return `/reports/generate?${sp.toString()}`;
  };

  const handleExport = async (fmt: "csv" | "pdf") => {
    try {
      await downloadAuthenticatedFile(exportUrl(fmt), `${reportType}_report.${fmt}`);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Export failed", "error");
    }
  };

  return (
    <div className="space-y-5 pb-16 lg:pb-0">
      <PageIntro
        title="Waste & Sales Reports"
        description="View daily, weekly, or monthly sales and food waste summaries, and download CSV or PDF copies."
      />
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={reportType}
            onChange={(e) => setReportType(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm font-medium"
          >
            {REPORT_TYPES.map((rt) => (
              <option key={rt.key} value={rt.key}>{rt.label}</option>
            ))}
          </select>
          <select
            value={mealSlot}
            onChange={(e) => setMealSlot(e.target.value)}
            className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm"
          >
            <option value="">All Meal Slots</option>
            <option value="Breakfast">Breakfast</option>
            <option value="Lunch">Lunch</option>
            <option value="Snacks">Snacks</option>
            <option value="Dinner">Dinner</option>
          </select>
        </div>

        <div className="flex items-center gap-2">
          <button type="button" onClick={() => handleExport("csv")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800">
            <Download className="h-4 w-4 text-[#16A34A]" /> Export CSV
          </button>
          <button type="button" onClick={() => handleExport("pdf")} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-[#0F172A] text-white text-xs font-medium">
            <FileText className="h-4 w-4" /> Export PDF
          </button>
        </div>
      </Card>

      {report && (
        <Card className="overflow-hidden">
          <div className="p-4 border-b border-slate-200 dark:border-slate-800">
            <h2 className="text-base font-semibold">{report.title}</h2>
            <p className="text-xs text-[#64748B]">{report.subtitle} ({report.row_count} rows)</p>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
                <tr>
                  {report.headers.map((h) => (
                    <th key={h} className="px-4 py-3 text-left">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {loading ? (
                  <tr><td colSpan={report.headers.length} className="p-6 text-center text-[#64748B]">Loading report...</td></tr>
                ) : report.rows.length === 0 ? (
                  <tr><td colSpan={report.headers.length} className="p-6 text-center text-[#64748B]">No records found for this report.</td></tr>
                ) : (
                  report.rows.map((row, idx) => (
                    <tr key={idx}>
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="px-4 py-2.5">{String(cell)}</td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
};
