import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { getHomePathForRole, loadSession } from "./auth/session";
import AnalyticsPage from "./pages/AnalyticsPage";
import EmployeeHome from "./pages/EmployeeHome";
import FinanceHome from "./pages/FinanceHome";
import LoginPage from "./pages/LoginPage";
import ManagerHome from "./pages/ManagerHome";
import PolicySettingsPage from "./pages/PolicySettingsPage";
import ProtectedRoute from "./routes/ProtectedRoute";

function RootRedirect() {
  const session = loadSession();
  const target = session ? getHomePathForRole(session.role) : null;
  return <Navigate to={target || "/login"} replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<RootRedirect />} />
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/employee"
          element={
            <ProtectedRoute allowedRole="EMPLOYEE">
              <EmployeeHome />
            </ProtectedRoute>
          }
        />
        <Route
          path="/manager"
          element={
            <ProtectedRoute allowedRole="MANAGER">
              <ManagerHome />
            </ProtectedRoute>
          }
        />
        <Route
          path="/manager/analytics"
          element={
            <ProtectedRoute allowedRole="MANAGER">
              <AnalyticsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/manager/policy"
          element={
            <ProtectedRoute allowedRole="MANAGER">
              <PolicySettingsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/finance"
          element={
            <ProtectedRoute allowedRole="FINANCE">
              <FinanceHome />
            </ProtectedRoute>
          }
        />
        <Route
          path="/finance/analytics"
          element={
            <ProtectedRoute allowedRole="FINANCE">
              <AnalyticsPage />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
