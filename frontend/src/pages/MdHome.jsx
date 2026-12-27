import { useEffect, useState } from "react";

import { ApiError, decideRoleChangeRequest, listRoleChangeRequests } from "../api/client";
import { loadSession } from "../auth/session";
import AppShell from "../components/AppShell";

function errorMessage(err) {
  if (err instanceof ApiError) {
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

export default function MdHome() {
  const user = loadSession();
  const [requests, setRequests] = useState([]);
  const [notes, setNotes] = useState({});
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function loadRequests() {
    try {
      const rows = await listRoleChangeRequests();
      setRequests(Array.isArray(rows) ? rows : []);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  useEffect(() => {
    loadRequests();
  }, [user?.id]);

  async function handleDecision(requestId, decision) {
    const note = (notes[requestId] || "").trim();
    if (!note) {
      setError("A note is required.");
      return;
    }
    setError("");
    setSuccess("");
    try {
      await decideRoleChangeRequest(requestId, decision, note);
      setSuccess(`Request ${decision === "APPROVE" ? "approved" : "rejected"}.`);
      await loadRequests();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <AppShell queueCount={requests.length}>
      <div className="ws-header">
        <div>
          <h1>Role Change Requests</h1>
          <p className="ws-subtitle">Approve or reject pending Finance-role requests.</p>
        </div>
      </div>
      <section className="ws-card">

        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}
        {success && (
          <div className="warning-banner" role="status">
            {success}
          </div>
        )}

        <section className="panel">
          <h2>Pending Finance-role requests</h2>
          {requests.length === 0 ? (
            <p className="empty-state">No pending requests</p>
          ) : (
            <div className="table-wrap">
              <table className="claim-table">
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Role</th>
                    <th>Note</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {requests.map((request) => (
                    <tr key={request.id}>
                      <td>{request.employee_name}</td>
                      <td>{request.role_code}</td>
                      <td>
                        <input
                          value={notes[request.id] || ""}
                          onChange={(event) =>
                            setNotes({ ...notes, [request.id]: event.target.value })
                          }
                        />
                      </td>
                      <td>
                        <button
                          className="btn btn-inline"
                          type="button"
                          onClick={() => handleDecision(request.id, "APPROVE")}
                        >
                          Approve
                        </button>
                        <button
                          className="btn btn-secondary btn-inline"
                          type="button"
                          onClick={() => handleDecision(request.id, "REJECT")}
                        >
                          Reject
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </section>
    </AppShell>
  );
}
