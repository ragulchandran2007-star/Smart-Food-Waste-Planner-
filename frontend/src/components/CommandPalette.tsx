import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Search, ArrowRight, Moon, Sun } from "lucide-react";

interface CommandItem {
  label: string;
  hint: string;
  to?: string;
  action?: () => void;
}

export const CommandPalette: React.FC<{
  open: boolean;
  onClose: () => void;
  onToggleTheme: () => void;
  dark: boolean;
}> = ({ open, onClose, onToggleTheme, dark }) => {
  const [query, setQuery] = useState("");
  const navigate = useNavigate();

  const items: CommandItem[] = [
    { label: "Today's Prep Sheet", hint: "Home · 7 a.m. kitchen plan", to: "/" },
    { label: "Manager Dashboard", hint: "KPIs & trends", to: "/dashboard" },
    { label: "What-If Cost Simulator", hint: "Live penalty sliders", to: "/simulator" },
    { label: "Demand Forecast", hint: "Likely demand range & sell-out adjustment", to: "/forecast" },
    { label: "Model Performance", hint: "Time-split accuracy & holdout CSV", to: "/model-performance" },
    { label: "Data Quality & EDA", hint: "Inventory reconciliation & closures", to: "/inventory" },
    { label: "Daily Service Records", hint: "CSV import & ledger", to: "/daily-records" },
    { label: "Event Calendar", hint: "Event scheduling & cancellations", to: "/events" },
    { label: "Food Items", hint: "Menu & shelf-life CRUD", to: "/food-items" },
    { label: "Analytics & Reports", hint: "12 reports + PDF/CSV export", to: "/reports" },
    { label: "Settings", hint: "Cost assumptions & demo reset", to: "/settings" },
    {
      label: dark ? "Switch to Light Mode" : "Switch to Dark Mode",
      hint: "Theme preference",
      action: () => {
        onToggleTheme();
        onClose();
      },
    },
  ];

  useEffect(() => {
    if (open) setQuery("");
  }, [open]);

  if (!open) return null;

  const filtered = items.filter(
    (it) =>
      it.label.toLowerCase().includes(query.toLowerCase()) ||
      it.hint.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="fixed inset-0 z-50 bg-black/50 flex items-start justify-center pt-20 p-4" onClick={onClose}>
      <div
        className="w-full max-w-lg bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-700 shadow-2xl overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-slate-200 dark:border-slate-800">
          <Search className="h-4 w-4 text-slate-400" />
          <input
            autoFocus
            type="text"
            placeholder="Jump to screen or action..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 bg-transparent text-sm outline-none"
          />
          <kbd className="px-1.5 py-0.5 text-[10px] rounded bg-slate-100 dark:bg-slate-800 text-slate-500">ESC</kbd>
        </div>
        <div className="max-h-72 overflow-y-auto p-2 space-y-1">
          {filtered.map((it) => (
            <button
              key={it.label}
              onClick={() => {
                if (it.to) {
                  navigate(it.to);
                  onClose();
                } else if (it.action) {
                  it.action();
                }
              }}
              className="w-full flex items-center justify-between px-3 py-2.5 rounded-lg text-left text-sm hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              <div>
                <div className="font-medium">{it.label}</div>
                <div className="text-xs text-[#64748B]">{it.hint}</div>
              </div>
              {it.action ? (
                dark ? <Sun className="h-4 w-4 text-amber-500" /> : <Moon className="h-4 w-4 text-slate-500" />
              ) : (
                <ArrowRight className="h-4 w-4 text-slate-400" />
              )}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
};
