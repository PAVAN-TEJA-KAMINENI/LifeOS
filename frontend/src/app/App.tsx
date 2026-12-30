import { Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth";
import { AppLayout } from "../layouts/AppLayout";
import { ActionsPage } from "../pages/ActionsPage";
import { ActivityPage } from "../pages/ActivityPage";
import { AssetDetailPage } from "../pages/AssetDetailPage";
import { AssetsPage } from "../pages/AssetsPage";
import { AuthPage } from "../pages/AuthPage";
import { DashboardPage } from "../pages/DashboardPage";
import { DocumentDetailPage } from "../pages/DocumentDetailPage";
import { DocumentsPage } from "../pages/DocumentsPage";
import { ObligationDetailPage } from "../pages/ObligationDetailPage";
import { ObligationsPage } from "../pages/ObligationsPage";
import { NotFoundPage, SettingsPage } from "../pages/UtilityPages";

export function App() {
  return (
    <AuthProvider>
      <Routes>
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route element={<AppLayout />}>
          <Route index element={<DashboardPage />} />
          <Route path="documents" element={<DocumentsPage />} />
          <Route
            path="documents/:documentId"
            element={<DocumentDetailPage />}
          />
          <Route path="obligations" element={<ObligationsPage />} />
          <Route
            path="obligations/:obligationId"
            element={<ObligationDetailPage />}
          />
          <Route path="assets" element={<AssetsPage />} />
          <Route path="assets/:assetId" element={<AssetDetailPage />} />
          <Route path="actions" element={<ActionsPage />} />
          <Route path="activity" element={<ActivityPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="home" element={<Navigate to="/" replace />} />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </AuthProvider>
  );
}
