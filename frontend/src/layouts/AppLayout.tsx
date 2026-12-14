import React, { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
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
import { Card } from "../components/ui";

const NAV_ITEMS = [
  { to: "/", label: "Today's Prep Sheet", icon: ChefHat },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/simulator", label: "What-If Simulator", icon: Sliders },
  { to: "/forecast", label: "Demand Forecast", icon: TrendingUp },
  { to: "/model-performance", label: "Model Performance", icon: Cpu },
  { to: "/inventory", label: "Data Quality & EDA", icon: DatabaseZap },
  { to: "/daily-records", label: "Daily Records", icon: ClipboardList },
  { to: "/events", label: "Event Calendar", icon: CalendarDays },
  { to: "/food-items", label: "Food Items", icon: UtensilsCrossed },
  { to: "/reports", label: "Analytics & Reports", icon: FileBarChart2 },
  { to: "/settings", label: "Settings", icon: Settings },
];

export const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [username, setUsername] = useState("manager");
  const [password, setPassword] = useState("canteen-manager-demo");

  const [dark, setDark] = useState<boolean>(() => {
    const saved = localStorage.getItem("canteen_theme");
    if (saved) return saved === "dark";
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false;
  });

  const location = useLocation();
  const { user, isManager, login, logout } = useAuth();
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

  const handleDemoLogin = async (u: string, p: string) => {
    try {
      await login(u, p);
      setLoginOpen(false);
      addToast(`Signed in as ${u}`);
    } catch (e: unknown) {
      addToast(e instanceof Error ? e.message : "Login failed", "error");
    }
  };

  return (
    <div className="min-h-screen flex relative bg-[#F4F8FB] dark:bg-[#070B14] text-[#0F172A] dark:text-slate-100 transition-colors duration-300">
      {/* Ambient Aurora + Grid Background Layer (Light & Dark Mode) */}
      <div className="fixed inset-0 z-0 pointer-events-none overflow-hidden" aria-hidden="true">
        <div className="absolute inset-0 sc-bg-grid" />
        {/* Top-left emerald/mint aurora */}
        <div className="sc-orb-a absolute -top-28 -left-24 h-[420px] w-[420px] rounded-full bg-emerald-400/20 dark:bg-emerald-500/15 blur-[110px]" />
        {/* Top-right sky/teal aurora */}
        <div className="sc-orb-b absolute -top-20 right-0 h-[380px] w-[380px] rounded-full bg-sky-400/18 dark:bg-cyan-500/12 blur-[110px]" />
        {/* Bottom-center warm amber/indigo glow */}
        <div className="sc-orb-a absolute -bottom-32 left-1/3 h-[360px] w-[460px] rounded-full bg-amber-300/15 dark:bg-indigo-500/12 blur-[120px]" />
      </div>

      {sidebarOpen && (
        <div className="fixed inset-0 z-30 bg-black/40 backdrop-blur-xs lg:hidden" onClick={() => setSidebarOpen(false)} />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-[#0B1120]/95 dark:bg-[#060A13]/90 backdrop-blur-xl border-r border-slate-800/80 text-slate-200 flex flex-col transition-transform duration-200 ${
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
          <button className="lg:hidden text-slate-400 hover:text-white" onClick={() => setSidebarOpen(false)} aria-label="Close sidebar">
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
                  `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? "bg-gradient-to-r from-[#16A34A] to-[#059669] text-white shadow-[0_6px_18px_-4px_rgba(22,163,74,0.55)]"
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

        <div className="p-4 border-t border-slate-800 text-xs text-slate-400 space-y-1">
          <div className="font-medium text-slate-300">Demo / Synthetic Mode</div>
          <div>54d Synthetic + 2d Spot Counts</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0 relative z-10">
        <header className="h-16 bg-white/75 dark:bg-[#0B1220]/75 backdrop-blur-xl border-b border-slate-200/80 dark:border-slate-800/80 px-4 lg:px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-2 rounded-lg border border-slate-200 dark:border-slate-700"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <div className="text-[11px] text-[#64748B] dark:text-slate-400">
                Smart Canteen / <span className="text-[#16A34A] font-medium">{currentNav.label}</span>
              </div>
              <h1 className="text-base lg:text-lg font-bold">{currentNav.label}</h1>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setCmdOpen(true)}
              className="hidden sm:inline-flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-slate-700 text-xs text-[#64748B] hover:bg-slate-50 dark:hover:bg-slate-800"
              title="Command Palette (Ctrl/Cmd+K)"
            >
              <Search className="h-3.5 w-3.5" />
              <span>Quick Jump</span>
              <kbd className="px-1 py-0.5 text-[10px] rounded bg-slate-100 dark:bg-slate-800">⌘K</kbd>
            </button>

            <button
              onClick={() => setDark((d) => !d)}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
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
                  className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
                  title="Sign out"
                  aria-label="Sign out"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <button
                onClick={() => setLoginOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#16A34A] hover:bg-[#059669] text-white text-xs font-semibold"
              >
                <LogIn className="h-3.5 w-3.5" /> Demo Login
              </button>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-white/85 dark:bg-[#0B1220]/85 backdrop-blur-xl border-t border-slate-200/80 dark:border-slate-800/80 grid grid-cols-4 h-14">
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
                  isActive ? "text-[#16A34A]" : "text-[#64748B]"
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

      {loginOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <Card className="max-w-sm w-full p-6">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-bold">Demo Sign In</h2>
              <button onClick={() => setLoginOpen(false)}><X className="h-5 w-5" /></button>
            </div>
            <p className="text-xs text-[#64748B] mb-4">
              Choose a demo role. Data shown is <strong>synthetic + 2-day spot counts</strong> for Cybernaut ML-05 evaluation.
            </p>
            <div className="grid grid-cols-2 gap-2 mb-4">
              <button
                onClick={() => handleDemoLogin("manager", "canteen-manager-demo")}
                className="px-3 py-2 rounded-lg bg-[#16A34A] text-white text-xs font-semibold"
              >
                One-Tap Manager
              </button>
              <button
                onClick={() => handleDemoLogin("viewer", "canteen-viewer-demo")}
                className="px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-semibold"
              >
                One-Tap Viewer
              </button>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleDemoLogin(username, password);
              }}
              className="space-y-3 text-xs border-t border-slate-200 dark:border-slate-800 pt-3"
            >
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
              />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Password"
                className="w-full px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent"
              />
              <button type="submit" className="w-full py-2 rounded-lg bg-[#0F172A] text-white font-semibold">
                Sign In
              </button>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
};
