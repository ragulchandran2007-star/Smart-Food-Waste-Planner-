import React, { Suspense, lazy } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { ToastProvider } from "./components/ToastContext";
import { AuthProvider, useAuth } from "./components/AuthContext";
import { SkeletonRows } from "./components/ui";

const RequireAuth: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) return <SkeletonRows rows={5} />;
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

const TodayPrepSheetPage = lazy(() =>
  import("./pages/TodayPrepSheetPage").then((m) => ({ default: m.TodayPrepSheetPage }))
);
const DashboardPage = lazy(() =>
  import("./pages/DashboardPage").then((m) => ({ default: m.DashboardPage }))
);
const FoodItemsPage = lazy(() =>
  import("./pages/FoodItemsPage").then((m) => ({ default: m.FoodItemsPage }))
);
const DailyRecordsPage = lazy(() =>
  import("./pages/DailyRecordsPage").then((m) => ({ default: m.DailyRecordsPage }))
);
const InventoryEdaPage = lazy(() =>
  import("./pages/InventoryEdaPage").then((m) => ({ default: m.InventoryEdaPage }))
);
const DemandForecastPage = lazy(() =>
  import("./pages/DemandForecastPage").then((m) => ({ default: m.DemandForecastPage }))
);
const CostSimulatorPage = lazy(() =>
  import("./pages/CostSimulatorPage").then((m) => ({ default: m.CostSimulatorPage }))
);
const ReportsPage = lazy(() =>
  import("./pages/ReportsPage").then((m) => ({ default: m.ReportsPage }))
);
const ModelPerformancePage = lazy(() =>
  import("./pages/ModelPerformancePage").then((m) => ({ default: m.ModelPerformancePage }))
);
const EventCalendarPage = lazy(() =>
  import("./pages/EventCalendarPage").then((m) => ({ default: m.EventCalendarPage }))
);
const SettingsPage = lazy(() =>
  import("./pages/SettingsPage").then((m) => ({ default: m.SettingsPage }))
);
const LoginPage = lazy(() =>
  import("./pages/LoginPage").then((m) => ({ default: m.LoginPage }))
);
const LegalPage = lazy(() =>
  import("./pages/LegalPage").then((m) => ({ default: m.LegalPage }))
);

export function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Suspense fallback={<SkeletonRows rows={5} />}>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/privacy" element={<LegalPage section="privacy" />} />
              <Route path="/terms" element={<LegalPage section="terms" />} />
              <Route path="/food-safety" element={<LegalPage section="food-safety" />} />
              <Route
                path="/*"
                element={
                  <RequireAuth>
                    <AppLayout>
                      <Routes>
                        <Route path="/" element={<TodayPrepSheetPage />} />
                        <Route path="/dashboard" element={<DashboardPage />} />
                        <Route path="/food-items" element={<FoodItemsPage />} />
                        <Route path="/daily-records" element={<DailyRecordsPage />} />
                        <Route path="/inventory" element={<InventoryEdaPage />} />
                        <Route path="/forecast" element={<DemandForecastPage />} />
                        <Route path="/planner" element={<TodayPrepSheetPage />} />
                        <Route path="/simulator" element={<CostSimulatorPage />} />
                        <Route path="/reports" element={<ReportsPage />} />
                        <Route path="/model-performance" element={<ModelPerformancePage />} />
                        <Route path="/events" element={<EventCalendarPage />} />
                        <Route path="/settings" element={<SettingsPage />} />
                        <Route path="*" element={<Navigate to="/" replace />} />
                      </Routes>
                    </AppLayout>
                  </RequireAuth>
                }
              />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  );
}

export default App;
