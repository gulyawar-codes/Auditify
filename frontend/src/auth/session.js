export const SESSION_STORAGE_KEY = "expenseAuditor.session";

export function getHomePathForSession(session) {
  if (!session || typeof session !== "object") {
    return null;
  }
  const roles = Array.isArray(session.roles) ? session.roles : [];
  if (roles.includes("HR_ADMIN")) {
    return "/hr";
  }
  if (roles.includes("MD")) {
    return "/md";
  }
  if (roles.includes("FINANCE")) {
    return "/finance";
  }
  if (session.has_reports) {
    return "/manager";
  }
  if (roles.includes("EMPLOYEE")) {
    return "/employee";
  }
  return null;
}

export function canAccessRoute(session, allowedRole) {
  if (!session) {
    return false;
  }
  const roles = Array.isArray(session.roles) ? session.roles : [];
  if (allowedRole === "AUTHENTICATED") {
    return getHomePathForSession(session) !== null;
  }
  if (allowedRole === "EMPLOYEE") {
    return roles.includes("EMPLOYEE");
  }
  if (allowedRole === "MANAGER") {
    return Boolean(session.has_reports);
  }
  if (allowedRole === "FINANCE") {
    return roles.includes("FINANCE");
  }
  if (allowedRole === "HR_ADMIN") {
    return roles.includes("HR_ADMIN");
  }
  if (allowedRole === "MD") {
    return roles.includes("MD");
  }
  return false;
}

function isValidSession(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    typeof value.id === "number" &&
    typeof value.email === "string" &&
    typeof value.token === "string" &&
    value.token.trim() !== "" &&
    Array.isArray(value.roles) &&
    getHomePathForSession(value) !== null
  );
}

export function saveSession(user) {
  if (!isValidSession(user)) {
    throw new Error("Cannot save invalid session payload.");
  }
  localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(user));
}

export function getAccessToken() {
  return loadSession()?.token || null;
}

export function loadSession() {
  const raw = localStorage.getItem(SESSION_STORAGE_KEY);
  if (!raw) {
    return null;
  }

  try {
    const parsed = JSON.parse(raw);
    if (!isValidSession(parsed)) {
      clearSession();
      return null;
    }
    return parsed;
  } catch {
    clearSession();
    return null;
  }
}

export function clearSession() {
  localStorage.removeItem(SESSION_STORAGE_KEY);
}
