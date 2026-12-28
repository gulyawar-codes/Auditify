export class ApiError extends Error {
  constructor(status, message, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function getApiBaseUrl() {
  const raw = import.meta.env.VITE_API_BASE_URL;
  const trimmed = typeof raw === "string" ? raw.trim().replace(/\/+$/, "") : "";
  if (!trimmed) {
    throw new ApiError(
      0,
      "Cannot reach the API: VITE_API_BASE_URL is not configured.",
    );
  }
  return trimmed;
}

async function parseJsonSafely(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function clearStoredSession() {
  try {
    localStorage.removeItem("expenseAuditor.session");
  } catch {
    // Ignore storage failures during logout.
  }
}

function redirectToLoginIfUnauthorized(status) {
  if (status !== 401) {
    return;
  }
  clearStoredSession();
  if (typeof window !== "undefined" && window.location.pathname !== "/login") {
    window.location.assign("/login");
  }
}

function authHeaders(extra = {}) {
  const token = (() => {
    try {
      const raw = localStorage.getItem("expenseAuditor.session");
      if (!raw) {
        return null;
      }
      const parsed = JSON.parse(raw);
      return typeof parsed?.token === "string" ? parsed.token : null;
    } catch {
      return null;
    }
  })();
  return token ? { ...extra, Authorization: `Bearer ${token}` } : extra;
}

export async function login(email, password) {
  const baseUrl = getApiBaseUrl();

  let response;
  try {
    response = await fetch(`${baseUrl}/api/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ email, password }),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the API");
  }

  const data = await parseJsonSafely(response);

  if (!response.ok) {
    const message =
      typeof data?.detail === "string"
        ? data.detail
        : "Login failed. Try again.";
    throw new ApiError(response.status, message, data);
  }

  return data;
}

export async function logout() {
  const baseUrl = getApiBaseUrl();
  try {
    await fetch(`${baseUrl}/api/auth/logout`, {
      method: "POST",
      headers: authHeaders(),
    });
  } catch {
    // The client still discards the token if the API is unreachable.
  }
}

function readErrorMessage(data, fallback) {
  if (typeof data?.detail === "string" && data.detail.trim()) {
    return data.detail;
  }
  return fallback;
}

async function requestJsonWithStatus(path, options = {}) {
  const baseUrl = getApiBaseUrl();

  let response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      ...options,
      headers: authHeaders(options.headers || {}),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the API");
  }

  const data = await parseJsonSafely(response);
  if (!response.ok) {
    redirectToLoginIfUnauthorized(response.status);
    throw new ApiError(
      response.status,
      readErrorMessage(data, "Request failed. Try again."),
      data,
    );
  }
  return { data, status: response.status };
}

async function requestJson(path, options = {}) {
  const { data } = await requestJsonWithStatus(path, options);
  return data;
}

export async function parseReceiptFile(employeeId, file) {
  const formData = new FormData();
  formData.append("employee_id", String(employeeId));
  formData.append("receipt_file", file);
  return requestJson("/api/receipts/parse", {
    method: "POST",
    body: formData,
  });
}

export async function submitClaim(employeeId, payload) {
  return requestJson("/api/claims", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      employee_id: employeeId,
      ...payload,
    }),
  });
}

export async function listClaims(employeeId, viewerId) {
  const params = new URLSearchParams({
    employee_id: String(employeeId),
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims?${params.toString()}`);
}

export async function getClaim(claimId, viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims/${claimId}?${params.toString()}`);
}

export async function listFlaggedClaims(viewerId) {
  const params = new URLSearchParams({
    status: "FLAGGED_FOR_AUDIT",
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims?${params.toString()}`);
}

export async function listFinanceQueue(viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/finance/queue?${params.toString()}`);
}

export async function financeReviewClaim(claimId, financeId, decision, note) {
  return requestJson(`/api/claims/${claimId}/finance-review`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      finance_id: financeId,
      decision,
      note,
    }),
  });
}

export async function listAutoApprovedClaims(viewerId) {
  const params = new URLSearchParams({
    status: "AUTO_APPROVED",
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims?${params.toString()}`);
}

export async function reviewClaim(claimId, managerId, decision, note) {
  return requestJson(`/api/claims/${claimId}/review`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      manager_id: managerId,
      decision,
      note,
    }),
  });
}

export async function getAuditLog(claimId, viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims/${claimId}/audit-log?${params.toString()}`);
}

export async function getMonthlySpend(viewerId, month) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  if (month) {
    params.set("month", month);
  }
  return requestJson(`/api/reports/monthly-spend?${params.toString()}`);
}

export async function getTopFlags(viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/reports/top-flags?${params.toString()}`);
}

function filenameFromDisposition(header, fallback) {
  if (!header) {
    return fallback;
  }
  const match = header.match(/filename="([^"]+)"/i);
  return match?.[1] || fallback;
}

export async function downloadReport(reportName, format, viewerId, month) {
  const baseUrl = getApiBaseUrl();
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
    format,
  });
  if (month) {
    params.set("month", month);
  }

  let response;
  try {
    response = await fetch(
      `${baseUrl}/api/reports/${reportName}/export?${params.toString()}`,
      { headers: authHeaders() },
    );
  } catch {
    throw new ApiError(0, "Cannot reach the API");
  }

  if (!response.ok) {
    const data = await parseJsonSafely(response);
    redirectToLoginIfUnauthorized(response.status);
    throw new ApiError(
      response.status,
      readErrorMessage(data, "Export failed. Try again."),
      data,
    );
  }

  const blob = await response.blob();
  const filename = filenameFromDisposition(
    response.headers.get("Content-Disposition"),
    `${reportName}.${format}`,
  );
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export async function downloadClaimRegister(format, viewerId) {
  return downloadReport("claims", format, viewerId);
}

export async function listPolicyLimits(viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/policy-limits?${params.toString()}`);
}

export async function updatePolicyLimit(policyId, payload) {
  return requestJson(`/api/policy-limits/${policyId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export async function listNotifications(limit = 20) {
  const params = new URLSearchParams({
    limit: String(limit),
  });
  return requestJson(`/api/notifications?${params.toString()}`);
}

export async function listEmployees() {
  return requestJson("/api/employees");
}

export async function listMyTeam() {
  return requestJson("/api/employees/me/team");
}

export async function getCurrentUser() {
  return requestJson("/api/auth/me");
}

export async function listDepartments() {
  return requestJson("/api/departments");
}

export async function listGrades() {
  return requestJson("/api/grades");
}

export async function createEmployee(payload) {
  return requestJsonWithStatus("/api/employees", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export async function updateEmployee(employeeId, payload) {
  return requestJsonWithStatus(`/api/employees/${employeeId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
}

export async function deactivateEmployee(employeeId) {
  return requestJson(`/api/employees/${employeeId}/deactivate`, {
    method: "POST",
  });
}

export async function activateEmployee(employeeId) {
  return requestJson(`/api/employees/${employeeId}/activate`, {
    method: "POST",
  });
}

export async function listRoleChangeRequests() {
  return requestJson("/api/role-change-requests");
}

export async function decideRoleChangeRequest(requestId, decision, note) {
  return requestJson(`/api/role-change-requests/${requestId}/decision`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ decision, note }),
  });
}

export async function listPolicyLimitChanges(viewerId, limit = 50) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
    limit: String(limit),
  });
  return requestJson(`/api/policy-limits/changes?${params.toString()}`);
}
