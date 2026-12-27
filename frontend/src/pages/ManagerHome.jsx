import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import {
  ApiError,
  getAuditLog,
  getClaim,
  listAutoApprovedClaims,
  listFlaggedClaims,
  reviewClaim,
} from "../api/client";
import { loadSession } from "../auth/session";
import { claimStatusLabel } from "../claimStatus";
import AppShell from "../components/AppShell";
import AuditLog from "../components/AuditLog";
import ClaimDetail from "../components/ClaimDetail";
import FlaggedQueue from "../components/FlaggedQueue";
import ReviewForm from "../components/ReviewForm";

function errorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "You cannot view this claim";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function queueErrorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "You cannot view the manager review queue";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function reviewErrorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "You cannot review this claim";
    }
    if (err.status === 409) {
      return "This claim was already decided";
    }
    if (err.status === 422) {
      return "A note is required";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

export default function ManagerHome() {
  const user = loadSession();
  const [activeTab, setActiveTab] = useState("needs");
  const [claims, setClaims] = useState([]);
  const [autoApprovedClaims, setAutoApprovedClaims] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [auditEntries, setAuditEntries] = useState(null);
  const [queueError, setQueueError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [auditError, setAuditError] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [isDetailLoading, setIsDetailLoading] = useState(false);
  const [isAuditLoading, setIsAuditLoading] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [notificationRefresh, setNotificationRefresh] = useState(0);

  async function loadQueue() {
    if (!user?.id) {
      return;
    }
    try {
      const [flaggedRows, autoRows] = await Promise.all([
        listFlaggedClaims(user.id),
        listAutoApprovedClaims(user.id),
      ]);
      const safeFlagged = Array.isArray(flaggedRows) ? flaggedRows : [];
      const safeAuto = Array.isArray(autoRows)
        ? autoRows.filter((row) => row.employee_id !== user.id)
        : [];
      setClaims(safeFlagged);
      setAutoApprovedClaims(safeAuto);
      setQueueError("");
      return { safeFlagged, safeAuto };
    } catch (err) {
      setQueueError(queueErrorMessage(err));
      return null;
    }
  }

  useEffect(() => {
    loadQueue();
  }, [user?.id]);

  async function loadSelectedClaim(claimId) {
    setSelectedId(claimId);
    setIsDetailLoading(true);
    setIsAuditLoading(true);
    setDetailError("");
    setAuditError("");
    setReviewError("");

    const [detailResult, auditResult] = await Promise.allSettled([
      getClaim(claimId, user.id),
      getAuditLog(claimId, user.id),
    ]);

    if (detailResult.status === "fulfilled") {
      setDetail(detailResult.value);
    } else {
      setDetail(null);
      setDetailError(errorMessage(detailResult.reason));
    }

    if (auditResult.status === "fulfilled") {
      setAuditEntries(Array.isArray(auditResult.value) ? auditResult.value : []);
    } else {
      setAuditEntries(null);
      setAuditError(errorMessage(auditResult.reason));
    }

    setIsDetailLoading(false);
    setIsAuditLoading(false);
  }

  async function handleReview(decision, note) {
    if (!selectedId) {
      return false;
    }
    setIsReviewing(true);
    setReviewError("");
    try {
      await reviewClaim(selectedId, user.id, decision, note);
      await loadQueue();
      await loadSelectedClaim(selectedId);
      setNotificationRefresh((value) => value + 1);
      return true;
    } catch (err) {
      setReviewError(reviewErrorMessage(err));
      if (err instanceof ApiError && err.status === 409) {
        await loadQueue();
      }
      return false;
    } finally {
      setIsReviewing(false);
    }
  }

  return (
    <AppShell queueCount={claims.length} notificationRefreshKey={notificationRefresh}>
      <div className="ws-header">
        <div>
          <h1>Manager Review Queue</h1>
          <p className="ws-subtitle">
            Review flagged claims from direct reports and inspect deterministic audit checks.
          </p>
        </div>
        <Link className="btn btn-inline" to="/submit">
          + Submit Claim
        </Link>
      </div>

      {queueError && (
        <div className="error-banner" role="alert">
          {queueError}
        </div>
      )}

      <div className="inline-tabs" role="tablist" aria-label="Claim queues">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "needs"}
          className={`inline-tab ${activeTab === "needs" ? "active" : ""}`}
          onClick={() => setActiveTab("needs")}
        >
          Needs review
          <span className={`count-pill ${claims.length > 0 ? "amber" : ""}`}>
            {claims.length}
          </span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "auto"}
          className={`inline-tab ${activeTab === "auto" ? "active" : ""}`}
          onClick={() => setActiveTab("auto")}
        >
          Auto-approved
          <span className="count-pill">{autoApprovedClaims.length}</span>
        </button>
      </div>

      <div className="split-layout">
        <div className="split-list-col ws-card">
          {activeTab === "needs" ? (
            <FlaggedQueue
              claims={claims}
              selectedId={selectedId}
              onSelect={loadSelectedClaim}
            />
          ) : (
            <section className="panel">
              <h2>Auto-approved claims</h2>
              {!autoApprovedClaims.length ? (
                <p className="empty-state">No auto-approved claims from other employees</p>
              ) : (
                <div className="table-wrap">
                  <table className="claim-table">
                    <thead>
                      <tr>
                        <th>Claim</th>
                        <th>Employee</th>
                        <th>Merchant</th>
                        <th>Amount</th>
                        <th>Date</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {autoApprovedClaims.map((claim) => (
                        <tr
                          key={claim.id}
                          className={claim.id === selectedId ? "selected" : ""}
                          onClick={() => loadSelectedClaim(claim.id)}
                        >
                          <td>{claim.id}</td>
                          <td>
                            {claim.employee_name
                              ? `${claim.employee_name} (${claim.employee_id})`
                              : claim.employee_id}
                          </td>
                          <td>{claim.merchant}</td>
                          <td>{`${claim.currency || "INR"} ${claim.amount}`}</td>
                          <td>{claim.expense_date}</td>
                          <td>{claimStatusLabel(claim.status)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </div>

        <div className="split-detail-col">
          {!selectedId && !isDetailLoading ? (
            <div className="detail-empty-card">
              Select a claim row on the left to inspect policy checks, decide, and view audit history.
            </div>
          ) : (
            <div className="ws-card">
              <ClaimDetail claim={detail} isLoading={isDetailLoading} error={detailError} />
              <ReviewForm
                claim={detail}
                managerId={user?.id}
                isSubmitting={isReviewing}
                error={reviewError}
                onReview={handleReview}
              />
              <AuditLog entries={auditEntries} isLoading={isAuditLoading} error={auditError} />
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
