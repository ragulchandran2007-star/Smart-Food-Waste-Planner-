import React, { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  UtensilsCrossed,
  ClipboardList,
  DatabaseZap,
  TrendingUp,
  ChefHat,
  Sliders,
  FileBarChart2,
  Cpu,
  CalendarDays,
  Settings,
  Bell,
  Sun,
  Moon,
  Menu,
  X,
  Leaf,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/food-items", label: "Food Items", icon: UtensilsCrossed },
  { to: "/daily-records", label: "Daily Records", icon: ClipboardList },
  { to: "/inventory", label: "Inventory & EDA", icon: DatabaseZap },
  { to: "/forecast", label: "Demand Forecast", icon: TrendingUp },
  { to: "/planner", label: "Preparation Planner", icon: ChefHat },
  { to: "/simulator", label: "Cost Simulator", icon: Sliders },
  { to: "/reports", label: "Analytics & Reports", icon: FileBarChart2 },
  { to: "/model-performance", label: "Model Performance", icon: Cpu },
  { to: "/events", label: "Event Calendar", icon: CalendarDays },
  { to: "/settings", label: "Settings", icon: Settings },
];

export const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [dark, setDark] = useState<boolean>(() => {
    const saved = localStorage.getItem("canteen_theme");
    return saved === "dark";
  });
  const location = useLocation();

  const currentNav = NAV_ITEMS.find((n) => n.to === location.pathname) || NAV_ITEMS[0];

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("canteen_theme", dark ? "dark" : "light");
  }, [dark]);

  const toggleTheme = () => {
    setDark((prev) => !prev);
  };

  return (
    <div className="min-h-screen flex bg-[#F8FAFC] dark:bg-[#0B1220] text-[#1E293B] dark:text-slate-100">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Left Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-[#101828] text-slate-200 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-lg bg-[#16A34A] flex items-center justify-center text-white shadow-sm">
              <Leaf className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-white leading-tight">Smart Canteen</div>
              <div className="text-[11px] text-slate-400">ML-05 Waste Planner</div>
            </div>
          </div>
          <button
            className="lg:hidden text-slate-400 hover:text-white"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-[#16A34A] text-white shadow-sm"
                      : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800 text-xs text-slate-400">
          <div className="font-medium text-slate-300">Cybernaut ML-05</div>
          <div>Local ML & Decision Engine</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Navigation */}
        <header className="h-16 bg-white dark:bg-[#111827] border-b border-slate-200 dark:border-slate-800 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-2 rounded-lg border border-slate-200 dark:border-slate-700"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open sidebar"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <div className="text-xs text-[#64748B] dark:text-slate-400">
                Smart Canteen / <span className="text-[#16A34A] font-medium">{currentNav.label}</span>
              </div>
              <h1 className="text-base lg:text-lg font-semibold text-[#101828] dark:text-white">
                {currentNav.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-50 text-[#059669] border border-emerald-200 dark:bg-emerald-950/50 dark:border-emerald-800">
              <span className="h-2 w-2 rounded-full bg-[#16A34A]" />
              Local Engine Active
            </span>

            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
              title="Toggle light/dark theme"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <NavLink
              to="/daily-records"
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 relative"
              aria-label="Stock-out alerts"
              title="View stock-out & reconciliation alerts"
            >
              <Bell className="h-4 w-4" />
              <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[#F59E0B]" />
            </NavLink>

            <div className="hidden md:flex items-center gap-2 pl-2 border-l border-slate-200 dark:border-slate-700">
              <div className="h-8 w-8 rounded-full bg-[#101828] text-white flex items-center justify-center text-xs font-bold">
                CM
              </div>
              <div className="text-xs leading-tight">
                <div className="font-semibold">Canteen Manager</div>
                <div className="text-[#64748B]">Operations Lead</div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
