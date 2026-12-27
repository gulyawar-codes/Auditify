import { useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";

import { listNotifications, logout } from "../api/client";
import { clearSession, getHomePathForSession, loadSession } from "../auth/session";
import { BrandMark } from "./BrandLogo";

function getInitials(name) {
  if (!name || typeof name !== "string") {
    return "U";
  }
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function getDisplayRole(user) {
  const roles = Array.isArray(user?.roles) ? user.roles : [];
  if (roles.includes("HR_ADMIN")) return "HR";
  if (roles.includes("MD")) return "MD";
  if (roles.includes("FINANCE")) return "FINANCE";
  if (user?.has_reports) return "MANAGER";
  return "EMPLOYEE";
}

function NavIcon({ name }) {
  switch (name) {
    case "queue":
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M9 11l3 3L22 4" />
          <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11" />
        </svg>
      );
    case "bell":
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
      );
    case "chart":
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <line x1="18" y1="20" x2="18" y2="10" />
          <line x1="12" y1="20" x2="12" y2="4" />
          <line x1="6" y1="20" x2="6" y2="14" />
        </svg>
      );
    case "sliders":
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <line x1="4" y1="21" x2="4" y2="14" />
          <line x1="4" y1="10" x2="4" y2="3" />
          <line x1="12" y1="21" x2="12" y2="12" />
          <line x1="12" y1="8" x2="12" y2="3" />
          <line x1="20" y1="21" x2="20" y2="16" />
          <line x1="20" y1="12" x2="20" y2="3" />
          <line x1="1" y1="14" x2="7" y2="14" />
          <line x1="9" y1="8" x2="15" y2="8" />
          <line x1="17" y1="16" x2="23" y2="16" />
        </svg>
      );
    case "plus":
      return (
        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true">
          <line x1="12" y1="5" x2="12" y2="19" />
          <line x1="5" y1="12" x2="19" y2="12" />
        </svg>
      );
    case "logout":
      return (
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
          <polyline points="16 17 21 12 16 7" />
          <line x1="21" y1="12" x2="9" y2="12" />
        </svg>
      );
    case "users":
      return (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
          <circle cx="9" cy="7" r="4" />
          <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
          <path d="M16 3.13a4 4 0 0 1 0 7.75" />
        </svg>
      );
    case "menu":
      return (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
          <line x1="3" y1="6" x2="21" y2="6" />
          <line x1="3" y1="12" x2="21" y2="12" />
          <line x1="3" y1="18" x2="21" y2="18" />
        </svg>
      );
    default:
      return null;
  }
}

export default function AppShell({
  children,
  queueCount = null,
  notificationCount = null,
  notificationRefreshKey = 0,
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const user = loadSession();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [fetchedNotifCount, setFetchedNotifCount] = useState(null);

  const roles = Array.isArray(user?.roles) ? user.roles : [];
  const isHr = roles.includes("HR_ADMIN");
  const isMd = roles.includes("MD");
  const isFinance = roles.includes("FINANCE");
  const isManager = Boolean(user?.has_reports);
  const isEmployee = roles.includes("EMPLOYEE");
  const roleLabel = getDisplayRole(user);
  const homePath = getHomePathForSession(user) || "/";

  const showSubmit = isEmployee;
  const showNotifications = true;
  const showMyClaims = (isHr || isMd) && isEmployee;
  const showReviewQueue = (isMd || isHr) && isManager;
  const showAnalytics = isManager || isFinance;
  const showPolicy = isManager;

  useEffect(() => {
    setSidebarOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (notificationCount !== null || !showNotifications || !user?.id) {
      return;
    }
    let cancelled = false;
    listNotifications()
      .then((rows) => {
        if (!cancelled) {
          setFetchedNotifCount(Array.isArray(rows) ? rows.length : 0);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setFetchedNotifCount(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [notificationCount, notificationRefreshKey, showNotifications, user?.id]);

  const badgeNotifCount = notificationCount !== null ? notificationCount : fetchedNotifCount;
  const isOnManagerQueue = location.pathname === "/manager";
  const isOnEmployeeClaims = location.pathname === "/employee";
  const primaryQueueCount =
    (showReviewQueue && isOnManagerQueue) || (showMyClaims && isOnEmployeeClaims)
      ? null
      : queueCount;
  const myClaimsCount = showMyClaims && isOnEmployeeClaims ? queueCount : null;
  const reviewQueueCount = showReviewQueue && isOnManagerQueue ? queueCount : null;

  let primaryLabel = "My Claims";
  let primaryIcon = "queue";
  if (isHr) {
    primaryLabel = "Employees";
    primaryIcon = "users";
  } else if (isMd) {
    primaryLabel = "Role Requests";
    primaryIcon = "queue";
  } else if (isFinance || isManager) {
    primaryLabel = "Review Queue";
    primaryIcon = "queue";
  }

  async function handleLogout() {
    await logout();
    clearSession();
    navigate("/login", { replace: true });
  }

  return (
    <div className={`app-shell ${sidebarOpen ? "app-shell-open" : ""}`}>
      <header className="app-mobile-bar dot-grid">
        <div className="app-mobile-bar-left">
          <button
            className="app-icon-btn"
            type="button"
            aria-label="Open navigation menu"
            aria-expanded={sidebarOpen}
            onClick={() => setSidebarOpen((open) => !open)}
          >
            <NavIcon name="menu" />
          </button>
          <Link to={homePath} className="app-mobile-brand">
            <BrandMark size={22} />
            <span>Auditify</span>
          </Link>
        </div>
        {showNotifications ? (
          <Link to="/notifications" className="app-mobile-bell" aria-label="Notifications">
            <NavIcon name="bell" />
            {badgeNotifCount > 0 ? (
              <span className="app-mobile-bell-badge">{badgeNotifCount > 99 ? "99+" : badgeNotifCount}</span>
            ) : null}
          </Link>
        ) : (
          <span className="app-topbar-role">{roleLabel}</span>
        )}
      </header>

      <div
        className="app-scrim"
        aria-hidden="true"
        onClick={() => setSidebarOpen(false)}
      />

      <aside className="app-sidebar dot-grid" aria-label="Primary navigation">
        <div className="app-sb-brand">
          <Link to={homePath} className="app-sb-brand-link">
            <span className="app-sb-logo">
              <BrandMark size={22} />
            </span>
            <span className="app-sb-name">Auditify</span>
          </Link>
          <span className="app-sb-role">{roleLabel}</span>
        </div>

        {showSubmit ? (
          <NavLink
            to="/submit"
            className={({ isActive }) => `app-sb-cta ${isActive ? "active" : ""}`}
          >
            <NavIcon name="plus" />
            <span>Submit Claim</span>
          </NavLink>
        ) : null}

        <div className="app-sb-section">Workspace</div>
        <nav className="app-sb-nav">
          <NavLink
            to={homePath}
            end
            className={({ isActive }) => `app-sb-link ${isActive ? "active" : ""}`}
          >
            <span className="app-sb-link-left">
              <NavIcon name={primaryIcon} />
              <span>{primaryLabel}</span>
            </span>
            {primaryQueueCount !== null && primaryQueueCount !== undefined ? (
              <span className={`app-sb-badge ${primaryQueueCount > 0 ? "amber" : ""}`}>
                {primaryQueueCount}
              </span>
            ) : null}
          </NavLink>

          {showMyClaims ? (
            <NavLink
              to="/employee"
              end
              className={({ isActive }) => `app-sb-link ${isActive ? "active" : ""}`}
            >
              <span className="app-sb-link-left">
                <NavIcon name="queue" />
                <span>My Claims</span>
              </span>
              {myClaimsCount !== null && myClaimsCount !== undefined ? (
                <span className={`app-sb-badge ${myClaimsCount > 0 ? "amber" : ""}`}>
                  {myClaimsCount}
                </span>
              ) : null}
            </NavLink>
          ) : null}

          {showReviewQueue ? (
            <NavLink
              to="/manager"
              end
              className={({ isActive }) => `app-sb-link ${isActive ? "active" : ""}`}
            >
              <span className="app-sb-link-left">
                <NavIcon name="queue" />
                <span>Review Queue</span>
              </span>
              {reviewQueueCount !== null && reviewQueueCount !== undefined ? (
                <span className={`app-sb-badge ${reviewQueueCount > 0 ? "amber" : ""}`}>
                  {reviewQueueCount}
                </span>
              ) : null}
            </NavLink>
          ) : null}

          {showNotifications ? (
            <NavLink
              to="/notifications"
              className={({ isActive }) => `app-sb-link ${isActive ? "active" : ""}`}
            >
              <span className="app-sb-link-left">
                <NavIcon name="bell" />
                <span>Notifications</span>
              </span>
              {badgeNotifCount !== null && badgeNotifCount !== undefined ? (
                <span className={`app-sb-badge ${badgeNotifCount > 0 ? "amber" : ""}`}>
                  {badgeNotifCount}
                </span>
              ) : null}
            </NavLink>
          ) : null}
        </nav>

        {showAnalytics || showPolicy ? (
          <>
            <div className="app-sb-section app-sb-section-gap">Insights &amp; Rules</div>
            <nav className="app-sb-nav">
              {showAnalytics ? (
                <NavLink
                  to={isFinance ? "/finance/analytics" : "/manager/analytics"}
                  className={({ isActive }) => `app-sb-link ${isActive ? "active" : ""}`}
                >
                  <span className="app-sb-link-left">
                    <NavIcon name="chart" />
                    <span>Analytics</span>
                  </span>
                </NavLink>
              ) : null}
              {showPolicy ? (
                <NavLink
                  to="/manager/policy"
                  className={({ isActive }) => `app-sb-link ${isActive ? "active" : ""}`}
                >
                  <span className="app-sb-link-left">
                    <NavIcon name="sliders" />
                    <span>Policy Settings</span>
                  </span>
                </NavLink>
              ) : null}
            </nav>
          </>
        ) : null}

        <div className="app-sb-footer">
          <NavLink
            to="/profile"
            className={({ isActive }) => `app-sb-profile ${isActive ? "active" : ""}`}
            aria-label="Open My Profile"
          >
            <span className="app-sb-avatar">{getInitials(user?.name)}</span>
            <div className="app-sb-profile-text">
              <div className="app-sb-profile-name">{user?.name || "User"}</div>
              <div className="app-sb-profile-meta">
                {user?.email || ""}
                {user?.department ? ` · ${user.department}` : ""}
              </div>
            </div>
          </NavLink>
          <button className="app-sb-logout" type="button" onClick={handleLogout}>
            <NavIcon name="logout" />
            <span>Log out</span>
          </button>
        </div>
      </aside>

      <main className="app-workspace">{children}</main>
    </div>
  );
}
