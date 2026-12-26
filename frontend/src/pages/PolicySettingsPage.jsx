import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  ApiError,
  listPolicyLimitChanges,
  listPolicyLimits,
  logout,
  updatePolicyLimit,
} from "../api/client";
import { clearSession, loadSession } from "../auth/session";
import { categoryLabel } from "../categories";

function errorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "Only a manager can access policy settings";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function buildDrafts(rows) {
  const drafts = {};
  for (const row of rows) {
    drafts[row.id] = {
      max_amount: String(row.max_amount),
      allow_weekend: Boolean(row.allow_weekend),
      reason: "",
    };
  }
  return drafts;
}

function formatTimestamp(value) {
  if (!value) {
    return "";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return String(value);
  }
  return date.toLocaleString();
}

export default function PolicySettingsPage() {
  const navigate = useNavigate();
  const user = loadSession();
  const [policies, setPolicies] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [changes, setChanges] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [saveSuccess, setSaveSuccess] = useState("");
  const [savingId, setSavingId] = useState(null);

  async function loadAll() {
    if (!user?.id) {
      return;
    }
    setIsLoading(true);
    setLoadError("");
    try {
      const [policyRows, changeRows] = await Promise.all([
        listPolicyLimits(user.id),
        listPolicyLimitChanges(user.id, 50),
      ]);
      const safePolicies = Array.isArray(policyRows) ? policyRows : [];
      setPolicies(safePolicies);
      setDrafts(buildDrafts(safePolicies));
      setChanges(Array.isArray(changeRows) ? changeRows : []);
    } catch (err) {
      setPolicies([]);
      setChanges([]);
      setLoadError(errorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadAll();
  }, [user?.id]);

  async function handleLogout() {
    await logout();
    clearSession();
    navigate("/login", { replace: true });
  }

  function updateDraft(policyId, field, value) {
    setDrafts((current) => ({
      ...current,
      [policyId]: {
        ...(current[policyId] || {}),
        [field]: value,
      },
    }));
  }

  async function handleSave(policy) {
    const draft = drafts[policy.id];
    if (!draft) {
      return;
    }
    const reason = (draft.reason || "").trim();
    if (!reason) {
      setSaveSuccess("");
      setSaveError("A reason is required to save policy changes.");
      return;
    }

    setSavingId(policy.id);
    setSaveError("");
    setSaveSuccess("");
    try {
      const updated = await updatePolicyLimit(policy.id, {
        manager_id: user.id,
        max_amount: String(draft.max_amount).trim(),
        allow_weekend: Boolean(draft.allow_weekend),
        reason,
        expected_max_amount: String(policy.max_amount),
        expected_allow_weekend: Boolean(policy.allow_weekend),
      });
      setSaveSuccess(
        `Saved ${updated.grade} ${categoryLabel(updated.category)} limit (INR ${updated.max_amount}).`,
      );
      await loadAll();
    } catch (err) {
      setSaveSuccess("");
      if (err instanceof ApiError && err.status === 409) {
        setSaveError(
          "This policy limit was updated by someone else. Values have been reloaded.",
        );
        await loadAll();
      } else {
        setSaveError(errorMessage(err));
      }
    } finally {
      setSavingId(null);
    }
  }

  return (
    <main className="page-shell employee-shell">
      <section className="card card-wide">
        <div className="page-header">
          <div>
            <span className="badge badge-manager">MANAGER</span>
            <h1>Policy settings</h1>
            <p className="subtitle">
              Edit per-person reimbursement limits and review recent changes.
            </p>
          </div>
          <div className="header-actions">
            <Link className="btn btn-secondary btn-inline" to="/manager">
              Back to manager home
            </Link>
            <button className="btn btn-secondary btn-inline" type="button" onClick={handleLogout}>
              Log out
            </button>
          </div>
        </div>

        {loadError && (
          <div className="error-banner" role="alert">
            {loadError}
          </div>
        )}
        {saveError && (
          <div className="error-banner" role="alert">
            {saveError}
          </div>
        )}
        {saveSuccess && (
          <div className="success-banner" role="status">
            {saveSuccess}
          </div>
        )}

        <section className="panel">
          <h2>Reimbursement limits</h2>
          {isLoading ? (
            <p className="empty-state">Loading policy limits...</p>
          ) : policies.length === 0 ? (
            <p className="empty-state">No policy limits configured.</p>
          ) : (
            <div className="table-wrap">
              <table className="claim-table policy-table">
                <thead>
                  <tr>
                    <th>Grade</th>
                    <th>Category</th>
                    <th>Limit (INR / person)</th>
                    <th>Weekend</th>
                    <th>Reason</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {policies.map((policy) => {
                    const draft = drafts[policy.id] || {
                      max_amount: String(policy.max_amount),
                      allow_weekend: Boolean(policy.allow_weekend),
                      reason: "",
                    };
                    const rowBusy = savingId === policy.id;
                    return (
                      <tr key={policy.id}>
                        <td>{policy.grade}</td>
                        <td>{categoryLabel(policy.category)}</td>
                        <td>
                          <input
                            className="policy-input"
                            aria-label={`${policy.grade} ${policy.category} limit`}
                            inputMode="decimal"
                            value={draft.max_amount}
                            onChange={(event) =>
                              updateDraft(policy.id, "max_amount", event.target.value)
                            }
                            disabled={rowBusy}
                          />
                        </td>
                        <td>
                          <input
                            type="checkbox"
                            aria-label={`${policy.grade} ${policy.category} allow weekend`}
                            checked={Boolean(draft.allow_weekend)}
                            onChange={(event) =>
                              updateDraft(policy.id, "allow_weekend", event.target.checked)
                            }
                            disabled={rowBusy}
                          />
                        </td>
                        <td>
                          <input
                            className="policy-input policy-reason-input"
                            aria-label={`${policy.grade} ${policy.category} reason`}
                            placeholder="Reason for change"
                            value={draft.reason}
                            onChange={(event) =>
                              updateDraft(policy.id, "reason", event.target.value)
                            }
                            disabled={rowBusy}
                          />
                        </td>
                        <td>
                          <button
                            className="btn btn-inline"
                            type="button"
                            disabled={rowBusy}
                            onClick={() => handleSave(policy)}
                          >
                            {rowBusy ? "Saving..." : "Save"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="panel">
          <h2>Change history</h2>
          {isLoading ? (
            <p className="empty-state">Loading change history...</p>
          ) : changes.length === 0 ? (
            <p className="empty-state">No policy changes recorded yet.</p>
          ) : (
            <div className="table-wrap">
              <table className="claim-table analytics-table">
                <thead>
                  <tr>
                    <th>Time</th>
                    <th>Actor</th>
                    <th>Grade</th>
                    <th>Category</th>
                    <th>Amount change</th>
                    <th>Weekend change</th>
                    <th>Reason</th>
                  </tr>
                </thead>
                <tbody>
                  {changes.map((entry) => (
                    <tr key={entry.id}>
                      <td>{formatTimestamp(entry.created_at)}</td>
                      <td>{entry.actor_name}</td>
                      <td>{entry.grade}</td>
                      <td>{categoryLabel(entry.category)}</td>
                      <td>
                        INR {entry.old_max_amount} → INR {entry.new_max_amount}
                      </td>
                      <td>
                        {entry.old_allow_weekend ? "Yes" : "No"} →{" "}
                        {entry.new_allow_weekend ? "Yes" : "No"}
                      </td>
                      <td>{entry.reason}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </section>
    </main>
  );
}
