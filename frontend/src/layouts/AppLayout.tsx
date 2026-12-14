import React, { useEffect, useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  ChefHat,
  LayoutDashboard,
  UtensilsCrossed,
  ClipboardList,
  DatabaseZap,
  TrendingUp,
  Sliders,
  FileBarChart2,
  Cpu,
  CalendarDays,
  Settings,
  Sun,
  Moon,
  Menu,
  X,
  Leaf,
  Search,
  LogIn,
  LogOut,
  ShieldCheck,
} from "lucide-react";
import { useAuth } from "../components/AuthContext";
import { useToast } from "../components/ToastContext";
import { CommandPalette } from "../components/CommandPalette";
import { LiveAmbientBackground } from "../components/LiveAmbientBackground";

const NAV_SECTIONS = [
  {
    title: "DAILY WORKSPACE",
    items: [
      { to: "/", label: "Prep Sheet", icon: ChefHat },
      { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { to: "/food-items", label: "Food Inventory", icon: UtensilsCrossed },
      { to: "/daily-records", label: "Daily Sales Log", icon: ClipboardList },
    ],
  },
  {
    title: "PLANNING & INSIGHTS",
    items: [
      { to: "/forecast", label: "Meal Forecast", icon: TrendingUp },
      { to: "/simulator", label: "Policy Simulator", icon: Sliders },
      { to: "/events", label: "Events & Holidays", icon: CalendarDays },
      { to: "/reports", label: "Waste Reports", icon: FileBarChart2 },
    ],
  },
  {
    title: "SETUP & HEALTH",
    items: [
      { to: "/inventory", label: "Data Health", icon: DatabaseZap },
      { to: "/model-performance", label: "Forecast Accuracy", icon: Cpu },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

const NAV_ITEMS = NAV_SECTIONS.flatMap((s) => s.items);

export const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const navigate = useNavigate();

  const [dark, setDark] = useState<boolean>(() => {
    const saved = localStorage.getItem("canteen_theme");
    if (saved) return saved === "dark";
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
  });

  const location = useLocation();
  const { user, isManager, logout } = useAuth();
  const { addToast } = useToast();
  const currentNav = NAV_ITEMS.find((n) => n.to === location.pathname) || NAV_ITEMS[0];

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("canteen_theme", dark ? "dark" : "light");
  }, [dark]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((o) => !o);
      } else if (e.key === "Escape") {
        setCmdOpen(false);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <div className="min-h-screen flex relative text-slate-900 dark:text-slate-100 transition-colors duration-300">
      {/* Live 60fps Canvas Mesh + Interactive Constellation Background */}
      <LiveAmbientBackground dark={dark} />

      {sidebarOpen && (
        <div className="fixed inset-0 z-30 bg-black/30 backdrop-blur-xs lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      {/* Pure Light Mode / Pure Dark Mode Frosted Sidebar (Linear / Vercel style) */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-white/95 dark:bg-[#0D1322]/95 backdrop-blur-xl border-r border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-slate-200/70 dark:border-slate-800/80">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-[#16A34A] to-[#059669] flex items-center justify-center text-white shadow-sm">
              <Leaf className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-bold text-slate-900 dark:text-white leading-tight">Smart Canteen</div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">Food Waste Planner</div>
            </div>
          </div>
          <button
            className="lg:hidden text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close sidebar"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title} className="space-y-1">
              <div className="px-3 pb-1 text-[10px] font-bold tracking-wider text-slate-400 dark:text-slate-500 uppercase">
                {section.title}
              </div>
              {section.items.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setSidebarOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2 rounded-xl text-sm transition-all ${
                        isActive
                          ? "bg-white dark:bg-emerald-500/15 text-slate-900 dark:text-emerald-300 font-semibold shadow-xs border border-slate-200/80 dark:border-emerald-500/30"
                          : "text-slate-600 dark:text-slate-400 font-medium hover:text-slate-900 dark:hover:text-white hover:bg-slate-200/50 dark:hover:bg-slate-800/60 border border-transparent"
                      }`
                    }
                  >
                    {({ isActive }) => (
                      <>
                        <Icon
                          className={`h-4 w-4 shrink-0 ${
                            isActive ? "text-[#16A34A] dark:text-emerald-400" : "text-slate-400 dark:text-slate-500"
                          }`}
                        />
                        <span>{item.label}</span>
                      </>
                    )}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="mx-3 mb-2 p-3 rounded-xl bg-emerald-50/90 dark:bg-emerald-950/30 border border-emerald-200/70 dark:border-emerald-800/40">
          <div className="text-xs font-bold text-slate-900 dark:text-white">Small actions. Less food waste.</div>
          <div className="text-[11px] text-slate-600 dark:text-slate-400 mt-0.5 leading-snug">
            Plan smarter today for a sustainable campus kitchen.
          </div>
        </div>

        <div className="p-4 border-t border-slate-200/70 dark:border-slate-800/80 text-xs text-slate-500 dark:text-slate-400 space-y-1.5">
          <div className="font-semibold text-slate-700 dark:text-slate-200">Sample + Spot Data Mode</div>
          <div>54d Sample + 2d Spot Counts</div>
          <div className="pt-1 flex flex-wrap gap-2 text-[11px]">
            <NavLink to="/privacy" className="hover:underline">Privacy</NavLink>
            <span>·</span>
            <NavLink to="/terms" className="hover:underline">Terms</NavLink>
            <span>·</span>
            <NavLink to="/food-safety" className="hover:underline">Food Safety</NavLink>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 relative z-10">
        <header className="h-16 bg-white/90 dark:bg-[#0D1322]/90 backdrop-blur-xl border-b border-slate-200 dark:border-slate-800 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white/80 dark:bg-slate-900/80"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <div className="text-[11px] text-slate-500 dark:text-slate-400">
                Smart Canteen / <span className="text-[#16A34A] dark:text-emerald-400 font-medium">{currentNav.label}</span>
              </div>
              <h1 className="text-base lg:text-lg font-bold text-slate-900 dark:text-white">{currentNav.label}</h1>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setCmdOpen(true)}
              className="hidden sm:inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200/80 dark:border-slate-700/80 bg-white/70 dark:bg-slate-900/60 text-xs text-slate-600 dark:text-slate-300 hover:bg-white dark:hover:bg-slate-800"
              title="Command Palette (Ctrl/Cmd+K)"
            >
              <Search className="h-3.5 w-3.5" />
              <span>Quick Jump</span>
              <kbd className="px-1 py-0.5 text-[10px] rounded bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">⌘K</kbd>
            </button>

            <button
              onClick={() => setDark((d) => !d)}
              className="p-2 rounded-lg border border-slate-200/80 dark:border-slate-700/80 bg-white/70 dark:bg-slate-900/60 text-slate-700 dark:text-slate-200 hover:bg-white dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4 text-slate-700" />}
            </button>

            {user ? (
              <div className="flex items-center gap-2 pl-2 border-l border-slate-200 dark:border-slate-700">
                <span
                  className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold ${
                    isManager
                      ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
                      : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                  }`}
                >
                  <ShieldCheck className="h-3.5 w-3.5" /> {user.username} ({user.role})
                </span>
                <button
                  onClick={() => {
                    logout();
                    addToast("Signed out");
                  }}
                  className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-white/70 dark:bg-slate-900/60 hover:bg-white dark:hover:bg-slate-800"
                  title="Sign out"
                  aria-label="Sign out"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => navigate("/login")}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-xs font-semibold shadow-xs"
              >
                <LogIn className="h-3.5 w-3.5" /> Sign In
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-white/85 dark:bg-[#090E1A]/85 backdrop-blur-2xl border-t border-slate-200/80 dark:border-slate-800/80 grid grid-cols-4 h-14">
        {[
          { to: "/", label: "Prep Sheet", icon: ChefHat },
          { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
          { to: "/simulator", label: "What-If", icon: Sliders },
          { to: "/events", label: "Events", icon: CalendarDays },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                `flex flex-col items-center justify-center text-[10px] font-medium ${
                  isActive ? "text-[#16A34A] dark:text-emerald-400" : "text-slate-500 dark:text-slate-400"
                }`
              }
            >
              <Icon className="h-4 w-4 mb-0.5" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>

      <CommandPalette open={cmdOpen} onClose={() => setCmdOpen(false)} onToggleTheme={() => setDark((d) => !d)} dark={dark} />
    </div>
  );
};
