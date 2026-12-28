import { useEffect, useMemo, useState } from "react";

import { ApiError, listNotifications } from "../api/client";
import { loadSession } from "../auth/session";
import { claimStatusLabel } from "../claimStatus";

function errorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function formatTimestamp(value) {
  if (!value) {
    return "";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return String(value);
  }
  return parsed.toLocaleString();
}

function getEffectiveRole(session) {
  const roles = Array.isArray(session?.roles) ? session.roles : [];
  if (roles.includes("FINANCE")) {
    return "FINANCE";
  }
  if (session?.has_reports) {
    return "MANAGER";
  }
  return "EMPLOYEE";
}

function getFilterChips(role) {
  if (role === "FINANCE") {
    return [
      { key: "ALL", label: "All", match: () => true },
      {
        key: "PENDING_FINANCE",
        label: "Action required",
        match: (item) =>
          item.status === "PENDING_FINANCE" &&
          (item.current_status ?? item.status) === "PENDING_FINANCE",
      },
      {
        key: "AUTO_APPROVED",
        label: "Auto-approved",
        match: (item) => item.status === "AUTO_APPROVED",
      },
      {
        key: "MANAGER_APPROVED",
        label: "Manager approved",
        match: (item) => item.status === "MANAGER_APPROVED",
      },
      {
        key: "FINANCE_APPROVED",
        label: "Finance approved",
        match: (item) => item.status === "FINANCE_APPROVED",
      },
      {
        key: "REJECTED",
        label: "Rejected",
        match: (item) => item.status === "REJECTED",
      },
    ];
  }

  if (role === "MANAGER") {
    return [
      { key: "ALL", label: "All", match: () => true },
      {
        key: "FLAGGED_FOR_AUDIT",
        label: "Action required",
        match: (item) =>
          item.status === "FLAGGED_FOR_AUDIT" &&
          (item.current_status ?? item.status) === "FLAGGED_FOR_AUDIT",
      },
      {
        key: "AUTO_APPROVED",
        label: "Auto-approved",
        match: (item) => item.status === "AUTO_APPROVED",
      },
      {
        key: "MANAGER_APPROVED",
        label: "Manager approved",
        match: (item) => item.status === "MANAGER_APPROVED",
      },
      {
        key: "PENDING_FINANCE",
        label: "Pending Finance",
        match: (item) => item.status === "PENDING_FINANCE",
      },
      {
        key: "FINANCE_APPROVED",
        label: "Finance approved",
        match: (item) => item.status === "FINANCE_APPROVED",
      },
      {
        key: "REJECTED",
        label: "Rejected",
        match: (item) => item.status === "REJECTED",
      },
    ];
  }

  return [
    { key: "ALL", label: "All", match: () => true },
    {
      key: "AUTO_APPROVED",
      label: "Auto-approved",
      match: (item) => item.status === "AUTO_APPROVED",
    },
    {
      key: "PENDING_REVIEW",
      label: "Pending review",
      match: (item) =>
        item.status === "SUBMITTED" ||
        item.status === "FLAGGED_FOR_AUDIT" ||
        item.status === "MANAGER_APPROVED" ||
        item.status === "PENDING_FINANCE",
    },
    {
      key: "FINANCE_APPROVED",
      label: "Finance approved",
      match: (item) => item.status === "FINANCE_APPROVED",
    },
    {
      key: "REJECTED",
      label: "Rejected",
      match: (item) => item.status === "REJECTED",
    },
  ];
}

function statusPillClass(status) {
  if (typeof status !== "string" || !status) {
    return "status-pill";
  }
  return `status-pill status-pill-${status.toLowerCase()}`;
}

export default function NotificationsPanel({
  refreshKey = 0,
  selectedClaimId = null,
  onSelect,
  onCountChange,
}) {
  const session = loadSession();
  const role = getEffectiveRole(session);
  const chips = useMemo(() => getFilterChips(role), [role]);

  const [items, setItems] = useState([]);
  const [activeFilter, setActiveFilter] = useState("ALL");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function loadNotifications() {
    setIsLoading(true);
    try {
      const rows = await listNotifications();
      const safeRows = Array.isArray(rows) ? rows : [];
      setItems(safeRows);
      setError("");
      onCountChange?.(safeRows.length);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadNotifications();
  }, [refreshKey]);

  const activeChip = chips.find((chip) => chip.key === activeFilter) || chips[0];
  const filteredItems = useMemo(
    () => items.filter((item) => activeChip.match(item)),
    [items, activeChip],
  );

  return (
    <section className="panel notifications-panel">
      <div className="notifications-header">
        <h2>Activity feed</h2>
        <button
          className="btn btn-secondary btn-inline"
          type="button"
          onClick={loadNotifications}
          disabled={isLoading}
        >
          {isLoading ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      <div className="notif-chips" role="group" aria-label="Filter notifications by status">
        {chips.map((chip) => {
          const count = items.filter((item) => chip.match(item)).length;
          const isActive = chip.key === activeChip.key;
          return (
            <button
              key={chip.key}
              type="button"
              className={`notif-chip ${isActive ? "active" : ""}`}
              aria-pressed={isActive}
              onClick={() => setActiveFilter(chip.key)}
            >
              <span>{chip.label}</span>
              <span className="notif-chip-count">{count}</span>
            </button>
          );
        })}
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
      {isLoading && !items.length ? (
        <p className="empty-state">Loading notifications…</p>
      ) : !items.length ? (
        <p className="empty-state">No recent activity</p>
      ) : !filteredItems.length ? (
        <p className="empty-state">No notifications match &ldquo;{activeChip.label}&rdquo;.</p>
      ) : (
        <ul className="notification-list">
          {filteredItems.map((item) => {
            const isSelected = selectedClaimId !== null && item.claim_id === selectedClaimId;
            return (
              <li key={item.id}>
                <button
                  className={`notification-item ${isSelected ? "selected" : ""}`}
                  type="button"
                  onClick={() => onSelect?.(item.claim_id)}
                >
                  <div className="notification-item-row">
                    <div>
                      <span className="notification-message">{item.message}</span>
                      <span className="notification-meta">
                        {item.merchant} · {item.actor_name} · {formatTimestamp(item.timestamp)}
                      </span>
                    </div>
                    <span className={statusPillClass(item.status)}>
                      {claimStatusLabel(item.status)}
                    </span>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
