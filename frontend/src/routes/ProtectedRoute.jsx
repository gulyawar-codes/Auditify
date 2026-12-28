import { Navigate } from "react-router-dom";

import { canAccessRoute, clearSession, getHomePathForSession, loadSession } from "../auth/session";

export default function ProtectedRoute({ allowedRole, children }) {
  const session = loadSession();

  if (!session) {
    return <Navigate to="/login" replace />;
  }

  if (!canAccessRoute(session, allowedRole)) {
    const ownHome = getHomePathForSession(session);
    if (!ownHome) {
      clearSession();
      return <Navigate to="/login" replace />;
    }
    return <Navigate to={ownHome} replace />;
  }

  return children;
}
