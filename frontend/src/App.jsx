import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import AnalyticsPage from "./pages/AnalyticsPage";
import EmployeeHome from "./pages/EmployeeHome";
import FinanceHome from "./pages/FinanceHome";
import HomePage from "./pages/HomePage";
import HrHome from "./pages/HrHome";
import LoginPage from "./pages/LoginPage";
import ManagerHome from "./pages/ManagerHome";
import MdHome from "./pages/MdHome";
import NotificationsPage from "./pages/NotificationsPage";
import PolicySettingsPage from "./pages/PolicySettingsPage";
import ProfilePage from "./pages/ProfilePage";
import SubmitClaimPage from "./pages/SubmitClaimPage";
import ProtectedRoute from "./routes/ProtectedRoute";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route
          path="/notifications"
          element={
            <ProtectedRoute allowedRole="AUTHENTICATED">
              <NotificationsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/submit"
          element={
            <ProtectedRoute allowedRole="EMPLOYEE">
              <SubmitClaimPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/employee"
          element={
            <ProtectedRoute allowedRole="EMPLOYEE">
              <EmployeeHome />
            </ProtectedRoute>
          }
        />
        <Route
          path="/profile"
          element={
            <ProtectedRoute allowedRole="AUTHENTICATED">
              <ProfilePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/team"
          element={<Navigate to="/profile?tab=team" replace />}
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
        <Route
          path="/hr"
          element={
            <ProtectedRoute allowedRole="HR_ADMIN">
              <HrHome />
            </ProtectedRoute>
          }
        />
        <Route
          path="/md"
          element={
            <ProtectedRoute allowedRole="MD">
              <MdHome />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
