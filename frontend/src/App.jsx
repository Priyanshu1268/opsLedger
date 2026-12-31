import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./context/AppContext";
import { AppShell } from "./components/AppShell";
import { OverviewPage } from "./pages/OverviewPage";
import { WorkspacePage } from "./pages/WorkspacePage";
import { OrdersPage } from "./pages/OrdersPage";
import { CustomersPage } from "./pages/CustomersPage";
import { ShipmentsPage } from "./pages/ShipmentsPage";
import { RefundsPage } from "./pages/RefundsPage";
import { PoliciesPage } from "./pages/PoliciesPage";
import { TracesPage } from "./pages/TracesPage";
import { EvaluationsPage } from "./pages/EvaluationsPage";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { SettingsPage } from "./pages/SettingsPage";

export default function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppShell />}>
            <Route index element={<OverviewPage />} />
            <Route path="/workspace" element={<WorkspacePage />} />
            <Route path="/orders" element={<OrdersPage />} />
            <Route path="/customers" element={<CustomersPage />} />
            <Route path="/shipments" element={<ShipmentsPage />} />
            <Route path="/refunds" element={<RefundsPage />} />
            <Route path="/policies" element={<PoliciesPage />} />
            <Route path="/traces" element={<TracesPage />} />
            <Route path="/evaluations" element={<EvaluationsPage />} />
            <Route path="/audit-logs" element={<AuditLogsPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </AppProvider>
  );
}
