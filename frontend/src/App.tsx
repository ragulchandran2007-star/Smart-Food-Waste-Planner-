import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { ToastProvider } from "./components/ToastContext";
import { DashboardPage } from "./pages/DashboardPage";
import { FoodItemsPage } from "./pages/FoodItemsPage";
import { DailyRecordsPage } from "./pages/DailyRecordsPage";
import { InventoryEdaPage } from "./pages/InventoryEdaPage";
import { DemandForecastPage } from "./pages/DemandForecastPage";
import { PreparationPlannerPage } from "./pages/PreparationPlannerPage";
import { CostSimulatorPage } from "./pages/CostSimulatorPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ModelPerformancePage } from "./pages/ModelPerformancePage";
import { EventCalendarPage } from "./pages/EventCalendarPage";
import { SettingsPage } from "./pages/SettingsPage";

export function App() {
  return (
    <ToastProvider>
      <BrowserRouter>
        <AppLayout>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/food-items" element={<FoodItemsPage />} />
            <Route path="/daily-records" element={<DailyRecordsPage />} />
            <Route path="/inventory" element={<InventoryEdaPage />} />
            <Route path="/forecast" element={<DemandForecastPage />} />
            <Route path="/planner" element={<PreparationPlannerPage />} />
            <Route path="/simulator" element={<CostSimulatorPage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/model-performance" element={<ModelPerformancePage />} />
            <Route path="/events" element={<EventCalendarPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AppLayout>
      </BrowserRouter>
    </ToastProvider>
  );
}

export default App;
