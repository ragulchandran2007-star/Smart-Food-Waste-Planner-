import React, { useEffect, useState } from "react";
import { CalendarDays, Plus, XCircle, X } from "lucide-react";
import { api } from "../services/api";
import { CanteenEvent } from "../types";
import { useToast } from "../components/ToastContext";

export const EventCalendarPage: React.FC = () => {
  const [events, setEvents] = useState<CanteenEvent[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    title: "",
    event_date: "2026-12-10",
    event_type: "Campus Event",
    status: "Planned",
    expected_impact_pct: 25,
    impact_basis: "Historical campus event uplift",
    description: "",
  });
  const { addToast } = useToast();

  const load = async () => {
    try {
      setEvents(await api.listEvents());
    } catch (e: any) {
      addToast(e.message, "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.createEvent({ ...form, expected_impact_pct: Number(form.expected_impact_pct) });
      addToast(`Added event '${form.title}'`);
      setModalOpen(false);
      load();
    } catch (e: any) {
      addToast(e.message, "error");
    }
  };

  const handleCancel = async (ev: CanteenEvent) => {
    try {
      await api.cancelEvent(ev.id);
      addToast(`Cancelled '${ev.title}' — demand forecasts & prep plans will respond on regeneration.`, "warning");
      load();
    } catch (e: any) {
      addToast(e.message, "error");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between bg-white dark:bg-slate-900 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
        <div>
          <h2 className="text-sm font-semibold">Campus Event, Exam & Closure Calendar</h2>
          <p className="text-xs text-[#64748B]">Cancelling a planned event immediately updates active demand features (AT-02).</p>
        </div>
        <button
          onClick={() => setModalOpen(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium"
        >
          <Plus className="h-4 w-4" /> Add Event
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {events.map((ev) => (
          <div key={ev.id} className="bg-white dark:bg-slate-900 rounded-xl border border-slate-200 dark:border-slate-800 p-5 flex flex-col justify-between">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <CalendarDays className="h-4 w-4 text-[#16A34A]" />
                  <h3 className="font-semibold text-sm">{ev.title}</h3>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                    ev.status === "Cancelled"
                      ? "bg-red-100 text-red-800"
                      : ev.status === "Planned"
                      ? "bg-emerald-100 text-emerald-800"
                      : "bg-slate-100 text-slate-700"
                  }`}
                >
                  {ev.status}
                </span>
              </div>
              <div className="text-xs text-[#64748B] mt-1.5">
                {ev.event_date} · <strong>{ev.event_type}</strong> · Expected Impact:{" "}
                <span className="font-semibold text-[#101828] dark:text-white">
                  {ev.expected_impact_pct >= 0 ? `+${ev.expected_impact_pct}%` : `${ev.expected_impact_pct}%`}
                </span>
              </div>
              {ev.description && <p className="text-xs text-[#64748B] mt-2">{ev.description}</p>}
              <div className="text-[11px] text-slate-400 mt-1">Basis: {ev.impact_basis}</div>
            </div>

            {ev.status === "Planned" && (
              <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex justify-end">
                <button
                  onClick={() => handleCancel(ev)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-red-200 text-red-700 hover:bg-red-50 text-xs font-medium"
                >
                  <XCircle className="h-3.5 w-3.5" /> Cancel Event
                </button>
              </div>
            )}
          </div>
        ))}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-md w-full p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold">Add Calendar Event</h2>
              <button onClick={() => setModalOpen(false)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-medium mb-1">Event Title</label>
                <input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Date</label>
                  <input type="date" required value={form.event_date} onChange={(e) => setForm({ ...form, event_date: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent" />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Type</label>
                  <select value={form.event_type} onChange={(e) => setForm({ ...form, event_type: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white dark:bg-slate-900">
                    <option value="Campus Event">Campus Event</option>
                    <option value="Exam">Exam</option>
                    <option value="Holiday">Holiday</option>
                    <option value="Closure">Closure</option>
                    <option value="Special">Special</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Expected Impact (%)</label>
                <input type="number" min="-100" max="200" value={form.expected_impact_pct} onChange={(e) => setForm({ ...form, expected_impact_pct: Number(e.target.value) })} className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Description</label>
                <textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-transparent" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium">Save Event</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
