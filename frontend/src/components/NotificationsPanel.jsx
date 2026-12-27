import { useEffect, useState } from "react";

import { ApiError, listNotifications } from "../api/client";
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

export default function NotificationsPanel({ refreshKey = 0, onSelect }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function loadNotifications() {
    setIsLoading(true);
    try {
      const rows = await listNotifications();
      setItems(Array.isArray(rows) ? rows : []);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadNotifications();
  }, [refreshKey]);

  return (
    <section className="panel notifications-panel">
      <div className="notifications-header">
        <h2>Notifications</h2>
        <button
          className="btn btn-secondary btn-inline"
          type="button"
          onClick={loadNotifications}
          disabled={isLoading}
        >
          Refresh
        </button>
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
      ) : (
        <ul className="notification-list">
          {items.map((item) => (
            <li key={item.id}>
              <button
                className="notification-item"
                type="button"
                onClick={() => onSelect?.(item.claim_id)}
              >
                <span className="notification-message">{item.message}</span>
                <span className="notification-meta">
                  {item.merchant} · {claimStatusLabel(item.status)} · {item.actor_name} ·{" "}
                  {formatTimestamp(item.timestamp)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
