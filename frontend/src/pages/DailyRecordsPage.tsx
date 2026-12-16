import React, { useEffect, useState } from "react";
import { Plus, Upload, Download, AlertTriangle, CheckCircle2, Wrench, X, Edit2, Trash2 } from "lucide-react";
import { api, downloadAuthenticatedFile } from "../services/api";

function getTodayLocalDate(): string {
  const now = new Date();
  const yyyy = now.getFullYear();
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  const dd = String(now.getDate()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd}`;
}

function normalizeIntInput(raw: string): string {
  if (raw === "") return "";
  return raw.replace(/[^\d]/g, "").replace(/^0+(?=\d)/, "");
}
import type { CsvPreviewResponse, DailyRecord, FoodItem } from "../types";
import { useToast } from "../components/ToastContext";
import { useAuth } from "../components/AuthContext";
import { Badge, Card, PageIntro } from "../components/ui";

export const DailyRecordsPage: React.FC = () => {
  const [records, setRecords] = useState<DailyRecord[]>([]);
  const [items, setItems] = useState<FoodItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [censoredOnly, setCensoredOnly] = useState(false);
  const [mismatchOnly, setMismatchOnly] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [editingRecordId, setEditingRecordId] = useState<number | null>(null);
  const [fixTarget, setFixTarget] = useState<DailyRecord | null>(null);
  const [fixDisposal, setFixDisposal] = useState(0);
  const [fixNote, setFixNote] = useState("");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvPreview, setCsvPreview] = useState<CsvPreviewResponse | null>(null);
  const { addToast } = useToast();
  const { isManager } = useAuth();

  const [form, setForm] = useState({
    service_date: getTodayLocalDate(),
    meal_slot: "Lunch",
    item_id: 1,
    units_prepared: "100",
    units_sold: "90",
    leftover_units: "10",
    other_disposal_units: "0",
    stock_out_flag: false,
    stock_out_time: "",
    price_band: "Standard",
    day_type: "Weekday",
    event_flag: false,
    is_closure_day: false,
    data_source: "manual_log",
    notes: "",
  });

  const load = async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = { page: String(page), page_size: "20" };
      if (censoredOnly) params.censored_only = "true";
      if (mismatchOnly) params.mismatch_only = "true";
      const [recRes, itemRes] = await Promise.all([
        api.listDailyRecords(params),
        api.listFoodItems({ active_only: true }),
      ]);
      setRecords(recRes.items);
      setTotal(recRes.total);
      setItems(itemRes);
      if (itemRes.length > 0) {
        setForm((f) => {
          if (itemRes.some((it) => it.id === f.item_id)) return f;
          return {
            ...f,
            item_id: itemRes[0].id,
            meal_slot: itemRes[0].meal_slot,
            price_band: itemRes[0].price_band || "Standard",
          };
        });
      }
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to load records", "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [page, censoredOnly, mismatchOnly]);

  const openCreate = () => {
    setEditingRecordId(null);
    const first = items[0];
    setForm({
      service_date: getTodayLocalDate(),
      meal_slot: first?.meal_slot || "Lunch",
      item_id: first?.id || 1,
      units_prepared: "100",
      units_sold: "90",
      leftover_units: "10",
      other_disposal_units: "0",
      stock_out_flag: false,
      stock_out_time: "",
      price_band: first?.price_band || "Standard",
      day_type: "Weekday",
      event_flag: false,
      is_closure_day: false,
      data_source: "manual_log",
      notes: "",
    });
    setAddOpen(true);
  };

  const openEdit = (r: DailyRecord) => {
    setEditingRecordId(r.id);
    setForm({
      service_date: r.service_date,
      meal_slot: r.meal_slot,
      item_id: r.item_id,
      units_prepared: String(r.units_prepared),
      units_sold: String(r.units_sold),
      leftover_units: String(r.leftover_units),
      other_disposal_units: String(r.other_disposal_units),
      stock_out_flag: r.stock_out_flag,
      stock_out_time: r.stock_out_time || "",
      price_band: r.price_band || "Standard",
      day_type: r.day_type || "Weekday",
      event_flag: r.event_flag,
      is_closure_day: r.is_closure_day,
      data_source: r.data_source || "manual_log",
      notes: r.notes || "",
    });
    setAddOpen(true);
  };

  const handleDelete = async (r: DailyRecord) => {
    if (!window.confirm(`Delete daily record for ${r.item_name || "item"} on ${r.service_date}?`)) return;
    try {
      await api.deleteDailyRecord(r.id);
      addToast(`Deleted daily record (${r.service_date})`, "warning");
      load();
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to delete record", "error");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (form.units_prepared === "" || form.units_sold === "" || form.leftover_units === "") {
      addToast("Please enter Units Prepared, Units Sold, and Leftover Units.", "error");
      return;
    }
    const unitsPrepared = Number(form.units_prepared);
    const unitsSold = Number(form.units_sold);
    const leftoverUnits = Number(form.leftover_units);
    const otherDisposal = form.other_disposal_units === "" ? 0 : Number(form.other_disposal_units);
    try {
      if (editingRecordId) {
        const res = await api.updateDailyRecord(editingRecordId, {
          units_prepared: unitsPrepared,
          units_sold: unitsSold,
          leftover_units: leftoverUnits,
          other_disposal_units: otherDisposal,
          stock_out_flag: form.stock_out_flag,
          stock_out_time: form.stock_out_time || null,
          day_type: form.day_type,
          is_closure_day: form.is_closure_day,
          notes: form.notes || null,
        });
        if (res.reconciliation_status === "mismatch") {
          addToast(`Record updated with reconciliation mismatch (diff=${res.reconciliation_diff})`, "warning");
        } else {
          addToast("Daily record updated and reconciled");
        }
        setAddOpen(false);
        setEditingRecordId(null);
        load();
        return;
      }

      const selectedItem = items.find((it) => it.id === Number(form.item_id));
      if (!selectedItem) {
        addToast("Please add a food item in Food Inventory first.", "error");
        return;
      }
      const res = await api.createDailyRecord({
        ...form,
        item_id: selectedItem.id,
        meal_slot: selectedItem.meal_slot,
        price_band: selectedItem.price_band || form.price_band || "Standard",
        units_prepared: unitsPrepared,
        units_sold: unitsSold,
        leftover_units: leftoverUnits,
        other_disposal_units: otherDisposal,
        stock_out_time: form.stock_out_time || null,
      });
      if (res.reconciliation_status === "mismatch") {
        addToast(`Record saved with reconciliation mismatch (diff=${res.reconciliation_diff})`, "warning");
      } else {
        addToast("Daily record saved and reconciled (Prepared = Sold + Leftover)");
      }
      setAddOpen(false);
      load();
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to save record", "error");
    }
  };

  const handleReconcileFix = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fixTarget) return;
    try {
      await api.updateDailyRecord(fixTarget.id, {
        other_disposal_units: Number(fixDisposal),
        notes: `${fixTarget.notes ? fixTarget.notes + " | " : ""}Reconciled disposal: ${fixNote}`,
      });
      addToast(`Reconciled ${fixTarget.item_name} (${fixTarget.service_date}) without altering raw sales.`);
      setFixTarget(null);
      load();
    } catch (err: unknown) {
      addToast(err instanceof Error ? err.message : "Failed to update record", "error");
    }
  };

  const handleCsvPreview = async (file: File) => {
    if (!isManager) {
      addToast("Sign in as Demo Manager to import CSV records.", "warning");
      return;
    }
    setCsvFile(file);
    try {
      setCsvPreview(await api.previewCsvImport(file));
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Preview failed", "error");
    }
  };

  const handleCsvCommit = async () => {
    if (!csvFile) return;
    try {
      const res = await api.commitCsvImport(csvFile);
      addToast(`Imported ${res.inserted_rows} rows (skipped ${res.skipped_duplicates} duplicates, flagged ${res.flagged_mismatches} mismatches).`);
      setCsvPreview(null);
      setCsvFile(null);
      load();
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Import failed", "error");
    }
  };

  return (
    <div className="space-y-5 pb-16 lg:pb-0">
      <PageIntro
        title="Daily Sales Log"
        description="Record how many plates were prepared, sold, and left over each day, or upload a CSV file."
      />
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={censoredOnly} onChange={(e) => { setPage(1); setCensoredOnly(e.target.checked); }} />
            <span>Sold Out Early Only</span>
          </label>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={mismatchOnly} onChange={(e) => { setPage(1); setMismatchOnly(e.target.checked); }} />
            <span>Count Mismatches (Prepared ≠ Sold + Leftover)</span>
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            id="daily-csv-input"
            type="file"
            accept=".csv"
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.target.value = "";
              if (file) handleCsvPreview(file);
            }}
          />
          <button
            type="button"
            onClick={() => document.getElementById("daily-csv-input")?.click()}
            className="inline-flex items-center gap-2 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <Upload className="h-4 w-4 text-[#16A34A]" /> Import CSV
          </button>
          <button
            type="button"
            onClick={() =>
              downloadAuthenticatedFile("/daily-records/export/csv", "daily_records.csv").catch((err) =>
                addToast(err instanceof Error ? err.message : "Download failed", "error"),
              )
            }
            className="inline-flex items-center gap-2 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
          >
            <Download className="h-4 w-4" /> Download CSV
          </button>
          <button
            onClick={() => {
              if (!isManager) {
                addToast("Sign in as a Manager to log records.", "warning");
                return;
              }
              openCreate();
            }}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] text-white text-xs font-medium"
          >
            <Plus className="h-4 w-4" /> Add Daily Entry
          </button>
        </div>
      </Card>

      {csvPreview && (
        <Card className="border-2 border-[#16A34A] p-4 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-semibold">CSV Import Preview: {csvPreview.filename}</h3>
              <p className="text-xs text-[#64748B]">
                Total: {csvPreview.total_rows} · Valid: {csvPreview.valid_rows} · Duplicates: {csvPreview.duplicate_rows} · Mismatches: {csvPreview.mismatch_rows} · Errors: {csvPreview.error_rows}
              </p>
            </div>
            <div className="flex gap-2">
              <button onClick={() => setCsvPreview(null)} className="px-3 py-1.5 rounded-lg border text-xs">Cancel</button>
              <button
                onClick={handleCsvCommit}
                disabled={csvPreview.valid_rows === 0}
                className="px-3 py-1.5 rounded-lg bg-[#16A34A] text-white text-xs font-medium disabled:opacity-50"
              >
                Confirm & Save Import
              </button>
            </div>
          </div>
          {csvPreview.errors?.length > 0 && (
            <div className="text-xs text-red-600 dark:text-red-400 bg-red-50/70 dark:bg-red-950/30 rounded-lg p-2.5 space-y-1">
              {csvPreview.errors.slice(0, 3).map((err, i) => (
                <div key={i}>Row {err.row}: {err.error}</div>
              ))}
            </div>
          )}
        </Card>
      )}

      <Card className="overflow-hidden">
        {/* Mobile card layout */}
        <div className="md:hidden divide-y divide-slate-100 dark:divide-slate-800">
          {records.map((r) => (
            <div key={r.id} className="p-4 space-y-2 text-xs">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-semibold text-sm">{r.item_name}</div>
                  <div className="text-[#64748B] font-mono">{r.service_date} · {r.meal_slot}</div>
                </div>
                <Badge variant={r.data_source === "observed_spot" ? "emerald" : "slate"}>{r.data_source}</Badge>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-1">
                <div><span className="text-[#64748B]">Prepared:</span> <strong>{r.units_prepared}</strong></div>
                <div><span className="text-[#64748B]">Sold:</span> <strong className="text-[#16A34A]">{r.units_sold}</strong></div>
                <div><span className="text-[#64748B]">Left:</span> <strong className="text-[#D97706]">{r.leftover_units}</strong></div>
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                {r.reconciliation_status === "matched" ? (
                  <span className="inline-flex items-center gap-1 text-[#16A34A] font-medium">
                    <CheckCircle2 className="h-3.5 w-3.5" /> Matched
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[#DC2626] font-medium">
                    <AlertTriangle className="h-3.5 w-3.5" /> Diff ({r.reconciliation_diff})
                  </span>
                )}
                <div className="flex items-center gap-1.5">
                  {r.is_censored && <Badge variant="amber">Sold Out ({r.stock_out_time || "Early"})</Badge>}
                  {isManager && (
                    <>
                      <button
                        type="button"
                        onClick={() => openEdit(r)}
                        aria-label={`Edit ${r.item_name} ${r.service_date}`}
                        className="p-1.5 rounded border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                      >
                        <Edit2 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(r)}
                        aria-label={`Delete ${r.item_name} ${r.service_date}`}
                        className="p-1.5 rounded border border-slate-200 dark:border-slate-700 hover:bg-red-50 text-red-600"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>

        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs text-[#64748B] uppercase">
              <tr>
                <th className="px-4 py-3 text-left">Date</th>
                <th className="px-4 py-3 text-left">Item</th>
                <th className="px-4 py-3 text-right">Prepared</th>
                <th className="px-4 py-3 text-right">Sold</th>
                <th className="px-4 py-3 text-right">Leftover</th>
                <th className="px-4 py-3 text-left">Reconciliation</th>
                <th className="px-4 py-3 text-left">Sell-Out Status</th>
                <th className="px-4 py-3 text-left">Source / Day Type</th>
                {isManager && <th className="px-4 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {loading ? (
                <tr>
                  <td colSpan={isManager ? 9 : 8} className="p-8 text-center text-[#64748B]">
                    Loading daily sales records...
                  </td>
                </tr>
              ) : records.length === 0 ? (
                <tr>
                  <td colSpan={isManager ? 9 : 8} className="p-8 text-center text-[#64748B]">
                    No daily sales records yet. Click <strong>Add Daily Entry</strong> or load the sample dataset from Preparation Sheet.
                  </td>
                </tr>
              ) : (
              records.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30">
                  <td className="px-4 py-2.5 font-mono text-xs">{r.service_date}</td>
                  <td className="px-4 py-2.5">
                    <div className="font-medium">{r.item_name}</div>
                    <div className="text-xs text-[#64748B]">{r.meal_slot}</div>
                  </td>
                  <td className="px-4 py-2.5 text-right font-medium">{r.units_prepared}</td>
                  <td className="px-4 py-2.5 text-right font-semibold text-[#16A34A]">{r.units_sold}</td>
                  <td className="px-4 py-2.5 text-right text-[#D97706]">{r.leftover_units}</td>
                  <td className="px-4 py-2.5">
                    {r.reconciliation_status === "matched" ? (
                      <span className="inline-flex items-center gap-1 text-xs text-[#16A34A] font-medium">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Matched
                      </span>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="inline-flex items-center gap-1 text-xs text-[#DC2626] font-medium">
                          <AlertTriangle className="h-3.5 w-3.5" /> Diff ({r.reconciliation_diff})
                        </span>
                        {isManager && (
                          <button
                            onClick={() => {
                              setFixTarget(r);
                              setFixDisposal(Math.max(0, r.reconciliation_diff));
                            }}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-100 text-amber-900 text-[11px] font-medium"
                          >
                            <Wrench className="h-3 w-3" /> Document Disposal
                          </button>
                        )}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-2.5">
                    {r.is_censored ? (
                      <Badge variant="amber">Censored ({r.stock_out_time || "Stock-out"})</Badge>
                    ) : (
                      <span className="text-xs text-slate-400">Uncensored</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-xs">
                    <Badge variant={r.data_source === "observed_spot" ? "emerald" : "slate"}>{r.data_source}</Badge>{" "}
                    <span className="text-[#64748B]">{r.day_type}</span>
                  </td>
                  {isManager && (
                    <td className="px-4 py-2.5 text-right space-x-1.5 whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => openEdit(r)}
                        title="Edit record"
                        aria-label={`Edit ${r.item_name} ${r.service_date}`}
                        className="p-1.5 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 inline-flex"
                      >
                        <Edit2 className="h-4 w-4 text-slate-500" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(r)}
                        title="Delete record"
                        aria-label={`Delete ${r.item_name} ${r.service_date}`}
                        className="p-1.5 rounded-md hover:bg-red-50 dark:hover:bg-red-900/30 inline-flex"
                      >
                        <Trash2 className="h-4 w-4 text-red-500" />
                      </button>
                    </td>
                  )}
                </tr>
              ))
              )}
            </tbody>
          </table>
        </div>
        <div className="px-4 py-3 border-t border-slate-200 dark:border-slate-800 flex items-center justify-between text-xs text-[#64748B]">
          <span>Showing page {page} ({total} total records)</span>
          <div className="flex gap-2">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="px-3 py-1 rounded border disabled:opacity-40">Previous</button>
            <button disabled={page * 20 >= total} onClick={() => setPage((p) => p + 1)} className="px-3 py-1 rounded border disabled:opacity-40">Next</button>
          </div>
        </div>
      </Card>

      {fixTarget && (
        <div
          className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="fix-disposal-title"
          onKeyDown={(e) => e.key === "Escape" && setFixTarget(null)}
        >
          <Card className="max-w-md w-full p-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-3">
              <h2 id="fix-disposal-title" className="text-base font-semibold">Document Other Disposal</h2>
              <button type="button" onClick={() => setFixTarget(null)} aria-label="Close disposal dialog"><X className="h-5 w-5" /></button>
            </div>
            <p className="text-xs text-[#64748B] mb-3">
              Raw prepared ({fixTarget.units_prepared}) and sold ({fixTarget.units_sold}) are never silently altered. Document verified spoilage/spill disposal units to reconcile.
            </p>
            <form onSubmit={handleReconcileFix} className="space-y-3 text-sm">
              <div>
                <label htmlFor="fix-disposal-units" className="block text-xs font-medium mb-1">Other Disposal Units</label>
                <input id="fix-disposal-units" type="number" min="0" required value={fixDisposal} onChange={(e) => setFixDisposal(e.target.value as unknown as number)} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div>
                <label htmlFor="fix-disposal-note" className="block text-xs font-medium mb-1">Reason / Note</label>
                <input id="fix-disposal-note" type="text" required value={fixNote} onChange={(e) => setFixNote(e.target.value)} placeholder="e.g. Verified kitchen spill" className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setFixTarget(null)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium">Save & Reconcile</button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {addOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-daily-record-title"
          onKeyDown={(e) => e.key === "Escape" && setAddOpen(false)}
        >
          <Card className="max-w-lg w-full p-6 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h2 id="add-daily-record-title" className="text-base font-semibold">
                {editingRecordId ? "Edit Daily Service Record" : "Log Daily Service Record"}
              </h2>
              <button type="button" onClick={() => setAddOpen(false)} aria-label="Close log daily service dialog"><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreate} className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              <div>
                <label htmlFor="daily-service-date" className="block text-xs font-medium mb-1">Service Date</label>
                <input id="daily-service-date" type="date" required disabled={Boolean(editingRecordId)} value={form.service_date} onChange={(e) => setForm({ ...form, service_date: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent disabled:opacity-60" />
              </div>
              <div>
                <label htmlFor="daily-food-item" className="block text-xs font-medium mb-1">Food Item</label>
                <select
                  id="daily-food-item"
                  disabled={items.length === 0 || Boolean(editingRecordId)}
                  value={items.some((x) => x.id === form.item_id) ? form.item_id : ""}
                  onChange={(e) => {
                    const it = items.find((x) => x.id === Number(e.target.value));
                    setForm({
                      ...form,
                      item_id: Number(e.target.value),
                      meal_slot: it?.meal_slot || form.meal_slot,
                      price_band: it?.price_band || "Standard",
                    });
                  }}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 disabled:opacity-60"
                >
                  {items.length === 0 ? (
                    <option value="">No food items yet — add one in Food Inventory</option>
                  ) : (
                    items.map((it) => (
                      <option key={it.id} value={it.id}>{it.item_code} — {it.name}</option>
                    ))
                  )}
                </select>
              </div>
              <div>
                <label htmlFor="daily-units-prepared" className="block text-xs font-medium mb-1">Units Prepared</label>
                <input id="daily-units-prepared" type="number" min="0" required value={form.units_prepared} onChange={(e) => setForm({ ...form, units_prepared: normalizeIntInput(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div>
                <label htmlFor="daily-units-sold" className="block text-xs font-medium mb-1">Units Sold</label>
                <input id="daily-units-sold" type="number" min="0" required value={form.units_sold} onChange={(e) => setForm({ ...form, units_sold: normalizeIntInput(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div>
                <label htmlFor="daily-leftover-units" className="block text-xs font-medium mb-1">Leftover Units</label>
                <input id="daily-leftover-units" type="number" min="0" required value={form.leftover_units} onChange={(e) => setForm({ ...form, leftover_units: normalizeIntInput(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div>
                <label htmlFor="daily-other-disposal" className="block text-xs font-medium mb-1">Other Disposal</label>
                <input id="daily-other-disposal" type="number" min="0" value={form.other_disposal_units} onChange={(e) => setForm({ ...form, other_disposal_units: normalizeIntInput(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div className="sm:col-span-2 flex flex-wrap items-center gap-4 pt-1">
                <label className="inline-flex items-center gap-2 text-xs">
                  <input type="checkbox" checked={form.stock_out_flag} onChange={(e) => setForm({ ...form, stock_out_flag: e.target.checked })} />
                  Sold Out Early (Sell-Out Adjustment)
                </label>
                <label className="inline-flex items-center gap-2 text-xs">
                  <input type="checkbox" checked={form.is_closure_day} onChange={(e) => setForm({ ...form, is_closure_day: e.target.checked, day_type: e.target.checked ? "Closure" : "Weekday" })} />
                  Manual Closure Day
                </label>
              </div>
              <div className="sm:col-span-2 flex justify-end gap-2 mt-3">
                <button type="button" onClick={() => setAddOpen(false)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
                <button type="submit" disabled={items.length === 0} className="px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium disabled:opacity-50">Save & Reconcile</button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
};
