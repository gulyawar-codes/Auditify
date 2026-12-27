import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { ApiError, getCurrentUser, listMyTeam } from "../api/client";
import { loadSession } from "../auth/session";
import AppShell from "../components/AppShell";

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

function errorMessage(err, fallback) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    return err.message || fallback;
  }
  return fallback;
}

export default function ProfilePage() {
  const sessionUser = loadSession();
  const [searchParams, setSearchParams] = useSearchParams();
  const [profile, setProfile] = useState(sessionUser);
  const [profileError, setProfileError] = useState("");
  const [members, setMembers] = useState([]);
  const [teamLoading, setTeamLoading] = useState(false);
  const [teamError, setTeamError] = useState("");

  const hasReports = Boolean(profile?.has_reports);
  const requestedTab = searchParams.get("tab") === "team" ? "team" : "profile";
  const activeTab = hasReports ? requestedTab : "profile";

  useEffect(() => {
    let cancelled = false;
    getCurrentUser()
      .then((fresh) => {
        if (!cancelled && fresh) {
          setProfile((current) => ({ ...current, ...fresh }));
          setProfileError("");
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setProfileError(errorMessage(err, "Could not refresh profile details."));
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function loadTeam() {
    setTeamLoading(true);
    setTeamError("");
    try {
      const rows = await listMyTeam();
      setMembers(Array.isArray(rows) ? rows : []);
    } catch (err) {
      setMembers([]);
      setTeamError(errorMessage(err, "Could not load direct reports."));
    } finally {
      setTeamLoading(false);
    }
  }

  useEffect(() => {
    if (hasReports) {
      loadTeam();
    }
  }, [hasReports]);

  function selectTab(nextTab) {
    if (nextTab === "team") {
      setSearchParams({ tab: "team" }, { replace: true });
    } else {
      setSearchParams({}, { replace: true });
    }
  }

  const roles = Array.isArray(profile?.roles) ? profile.roles : [];

  return (
    <AppShell>
      <div className="ws-header">
        <div>
          <h1>My Profile</h1>
          <p className="ws-subtitle">
            View your account details, reporting manager{hasReports ? ", and direct reports" : ""}.
          </p>
        </div>
        {activeTab === "team" ? (
          <button
            className="btn btn-secondary btn-inline"
            type="button"
            onClick={loadTeam}
            disabled={teamLoading}
          >
            {teamLoading ? "Refreshing…" : "Refresh"}
          </button>
        ) : null}
      </div>

      <div className="notif-chips" role="tablist" aria-label="Profile sections">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "profile"}
          className={`notif-chip ${activeTab === "profile" ? "active" : ""}`}
          onClick={() => selectTab("profile")}
        >
          Profile
        </button>
        {hasReports ? (
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "team"}
            className={`notif-chip ${activeTab === "team" ? "active" : ""}`}
            onClick={() => selectTab("team")}
          >
            <span>My Team</span>
            <span className="notif-chip-count">{members.length}</span>
          </button>
        ) : null}
      </div>

      {activeTab === "profile" ? (
        <section className="ws-card">
          {profileError ? (
            <div className="warning-banner" role="status">
              {profileError}
            </div>
          ) : null}

          <div className="profile-hero-row">
            <span className="profile-hero-avatar">{getInitials(profile?.name)}</span>
            <div>
              <h2 className="profile-hero-name">{profile?.name || "—"}</h2>
              <p className="profile-hero-sub">
                {profile?.designation || profile?.grade || "—"}
                {profile?.employee_code ? ` · ${profile.employee_code}` : ""}
              </p>
              <div className="profile-role-list">
                {roles.map((role) => (
                  <span key={role} className="badge" style={{ marginBottom: 0 }}>
                    {role}
                  </span>
                ))}
                {hasReports ? (
                  <span className="badge badge-manager" style={{ marginBottom: 0 }}>
                    REPORTING MANAGER
                  </span>
                ) : null}
              </div>
            </div>
          </div>

          <dl className="profile-grid">
            <dt>Employee ID</dt>
            <dd className="mono-label">{profile?.id ?? "—"}</dd>
            <dt>Employee code</dt>
            <dd className="mono-label">{profile?.employee_code || "—"}</dd>
            <dt>Email</dt>
            <dd>{profile?.email || "—"}</dd>
            <dt>Department</dt>
            <dd>{profile?.department || "—"}</dd>
            <dt>Grade</dt>
            <dd>{profile?.grade || "—"}</dd>
            <dt>Designation</dt>
            <dd>{profile?.designation || "—"}</dd>
            <dt>Reporting manager</dt>
            <dd>
              {profile?.manager_name && profile?.manager_id
                ? `${profile.manager_name} (#${profile.manager_id})`
                : profile?.manager_name ||
                  (profile?.manager_id
                    ? `#${profile.manager_id}`
                    : "Top of reporting chain (no manager assigned)")}
            </dd>
          </dl>
        </section>
      ) : (
        <section className="ws-card">
          {teamError ? (
            <div className="error-banner" role="alert">
              {teamError}
            </div>
          ) : null}

          {teamLoading ? (
            <p className="empty-state">Loading direct reports…</p>
          ) : !members.length ? (
            <p className="empty-state">No direct reports found.</p>
          ) : (
            <div className="table-wrap">
              <table className="claim-table">
                <thead>
                  <tr>
                    <th>Code</th>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Department</th>
                    <th>Grade</th>
                    <th>Designation</th>
                    <th>Pending claims</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {members.map((member) => (
                    <tr key={member.id}>
                      <td className="mono-label">{member.employee_code}</td>
                      <td>{member.name}</td>
                      <td>{member.email}</td>
                      <td>{member.department}</td>
                      <td>{member.grade}</td>
                      <td>{member.designation}</td>
                      <td className="tabular">{member.pending_claims_count ?? 0}</td>
                      <td>
                        <span
                          className={`status-pill ${
                            member.is_active
                              ? "status-pill-auto_approved"
                              : "status-pill-rejected"
                          }`}
                        >
                          {member.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </AppShell>
  );
}
