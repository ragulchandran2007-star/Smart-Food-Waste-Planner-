import React, { useEffect, useState } from "react";
import { CalendarDays, Plus, XCircle, X, Edit2, Trash2 } from "lucide-react";
import { api, getNextServiceDate } from "../services/api";
import type { CanteenEvent } from "../types";
import { useToast } from "../components/ToastContext";
import { useAuth } from "../components/AuthContext";
import { Badge, Card, PageIntro } from "../components/ui";

export const EventCalendarPage: React.FC = () => {
  const [events, setEvents] = useState<CanteenEvent[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState({
    title: "",
    event_date: getNextServiceDate(),
    event_type: "Campus Event" as CanteenEvent["event_type"],
    status: "Planned" as CanteenEvent["status"],
    expected_impact_pct: 25,
    impact_basis: "Historical campus event uplift",
    affected_meal_slots: "Lunch,Snacks",
    description: "",
  });
  const { addToast } = useToast();
  const { isManager } = useAuth();

  const load = async () => {
    try {
      setEvents(await api.listEvents());
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to load events", "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditingId(null);
    setForm({
      title: "",
      event_date: getNextServiceDate(),
      event_type: "Campus Event",
      status: "Planned",
      expected_impact_pct: 25,
      impact_basis: "Historical campus event uplift",
      affected_meal_slots: "Lunch,Snacks",
      description: "",
    });
    setModalOpen(true);
  };

  const openEdit = (ev: CanteenEvent) => {
    setEditingId(ev.id);
    setForm({
      title: ev.title,
      event_date: ev.event_date,
      event_type: ev.event_type,
      status: ev.status,
      expected_impact_pct: ev.expected_impact_pct,
      impact_basis: ev.impact_basis,
      affected_meal_slots: ev.affected_meal_slots,
      description: ev.description || "",
    });
    setModalOpen(true);
  };

  const handleDelete = async (ev: CanteenEvent) => {
    if (!isManager) {
      addToast("Only managers can delete events.", "warning");
      return;
    }
    if (!window.confirm(`Delete event '${ev.title}' (${ev.event_date})?`)) return;
    try {
      await api.deleteEvent(ev.id);
      addToast(`Deleted '${ev.title}'`, "warning");
      load();
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to delete event", "error");
    }
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    const title = form.title.trim();
    const impact = Number(form.expected_impact_pct);
    if (title.length < 2) {
      addToast("Event title must be at least 2 characters.", "error");
      return;
    }
    if (Number.isNaN(impact) || impact < -100 || impact > 200) {
      addToast("Expected impact (%) must be between -100 and 200.", "error");
      return;
    }
    const payload = {
      ...form,
      title,
      affected_meal_slots: form.affected_meal_slots.trim() || "All",
      expected_impact_pct: impact,
    };
    try {
      if (editingId) {
        await api.updateEvent(editingId, payload);
        addToast(`Updated event '${title}'`);
      } else {
        await api.createEvent(payload);
        addToast(`Added event '${title}'`);
      }
      setModalOpen(false);
      setEditingId(null);
      load();
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to save event", "error");
    }
  };

  const handleCancel = async (ev: CanteenEvent) => {
    if (!isManager) {
      addToast("Only managers can cancel events.", "warning");
      return;
    }
    try {
      await api.cancelEvent(ev.id);
      addToast(`Cancelled '${ev.title}' — affected meal slots (${ev.affected_meal_slots}) will update on regeneration.`, "warning");
      load();
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Failed to cancel event", "error");
    }
  };

  return (
    <div className="space-y-5 pb-16 lg:pb-0">
      <PageIntro
        title="Events & Holidays"
        description="Add campus events, exam days, holidays, or closure days so your meal forecasts stay accurate."
      />
      <Card className="p-4 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold">Campus Event, Exam & Closure Calendar</h2>
          <p className="text-xs text-[#64748B]">Cancelling a planned event immediately updates active demand features for affected meal slots.</p>
        </div>
        <button
          onClick={() => {
            if (!isManager) {
              addToast("Only managers can add events.", "warning");
              return;
            }
            openCreate();
          }}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium"
        >
          <Plus className="h-4 w-4" /> Add Event
        </button>
      </Card>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {events.map((ev) => (
          <Card key={ev.id} className="p-5 flex flex-col justify-between">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <CalendarDays className="h-4 w-4 text-[#16A34A]" />
                  <h3 className="font-semibold text-sm">{ev.title}</h3>
                </div>
                <Badge variant={ev.status === "Cancelled" ? "red" : ev.status === "Planned" ? "emerald" : "slate"}>
                  {ev.status}
                </Badge>
              </div>
              <div className="text-xs text-[#64748B] mt-1.5">
                {ev.event_date} · <strong>{ev.event_type}</strong> · Slots: <strong>{ev.affected_meal_slots}</strong> · Impact:{" "}
                <span className="font-semibold text-[#0F172A] dark:text-white">
                  {ev.expected_impact_pct >= 0 ? `+${ev.expected_impact_pct}%` : `${ev.expected_impact_pct}%`}
                </span>
              </div>
              {ev.description && <p className="text-xs text-[#64748B] mt-2">{ev.description}</p>}
              <div className="text-[11px] text-slate-400 mt-1">Basis: {ev.impact_basis}</div>
            </div>

            {isManager && (
              <div className="mt-4 pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap justify-end gap-2">
                <button
                  type="button"
                  onClick={() => openEdit(ev)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-medium"
                >
                  <Edit2 className="h-3.5 w-3.5" /> Edit
                </button>
                {ev.status === "Planned" && (
                  <button
                    type="button"
                    onClick={() => handleCancel(ev)}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-amber-200 text-amber-800 hover:bg-amber-50 text-xs font-medium"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Cancel
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleDelete(ev)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-red-200 text-red-700 hover:bg-red-50 text-xs font-medium"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Delete
                </button>
              </div>
            )}
          </Card>
        ))}
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <Card className="max-w-md w-full p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold">{editingId ? "Edit Calendar Event" : "Add Calendar Event"}</h2>
              <button onClick={() => setModalOpen(false)}><X className="h-5 w-5" /></button>
            </div>
            <form onSubmit={handleCreate} className="space-y-3 text-sm">
              <div>
                <label className="block text-xs font-medium mb-1">Event Title</label>
                <input required minLength={2} maxLength={150} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Date</label>
                  <input type="date" required value={form.event_date} onChange={(e) => setForm({ ...form, event_date: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Type</label>
                  <select value={form.event_type} onChange={(e) => setForm({ ...form, event_type: e.target.value as CanteenEvent["event_type"] })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900">
                    <option value="Campus Event">Campus Event</option>
                    <option value="Exam">Exam</option>
                    <option value="Holiday">Holiday</option>
                    <option value="Closure">Closure</option>
                    <option value="Special">Special</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-medium mb-1">Expected Impact (%)</label>
                  <input type="number" min="-100" max="200" step="any" value={form.expected_impact_pct} onChange={(e) => setForm({ ...form, expected_impact_pct: e.target.value as unknown as number })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Affected Meal Slots</label>
                  <input type="text" value={form.affected_meal_slots} onChange={(e) => setForm({ ...form, affected_meal_slots: e.target.value })} placeholder="Lunch,Snacks or All" className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Description</label>
                <textarea rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent" />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 rounded-lg border text-sm">Cancel</button>
                <button type="submit" className="px-4 py-2 rounded-lg bg-[#16A34A] text-white text-sm font-medium">Save Event</button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
};
