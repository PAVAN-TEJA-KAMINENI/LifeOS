import { Navigate, Route, Routes } from "react-router-dom";
import { AppLayout } from "../layouts/AppLayout";
import { AuthPage } from "../pages/AuthPage";
import { DashboardPage } from "../pages/DashboardPage";
import { CollectionPage } from "../pages/CollectionPage";
import { SettingsPage, NotFoundPage } from "../pages/UtilityPages";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="documents" element={<CollectionPage kind="documents" />} />
        <Route
          path="obligations"
          element={<CollectionPage kind="obligations" />}
        />
        <Route path="assets" element={<CollectionPage kind="assets" />} />
        <Route path="actions" element={<CollectionPage kind="actions" />} />
        <Route path="activity" element={<CollectionPage kind="activity" />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="home" element={<Navigate to="/" replace />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
