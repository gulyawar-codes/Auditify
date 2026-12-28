import { useEffect, useState } from "react";

import {
  ApiError,
  financeReviewClaim,
  getAuditLog,
  getClaim,
  listFinanceQueue,
} from "../api/client";
import { loadSession } from "../auth/session";
import { claimStatusLabel } from "../claimStatus";
import AppShell from "../components/AppShell";
import AuditLog from "../components/AuditLog";
import ClaimDetail from "../components/ClaimDetail";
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
      return "You cannot view the Finance review queue";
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

export default function FinanceHome() {
  const user = loadSession();
  const [claims, setClaims] = useState([]);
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
      const rows = await listFinanceQueue(user.id);
      setClaims(Array.isArray(rows) ? rows : []);
      setQueueError("");
    } catch (err) {
      setQueueError(queueErrorMessage(err));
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
      await financeReviewClaim(selectedId, user.id, decision, note);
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
          <h1>Finance Review Queue</h1>
          <p className="ws-subtitle">
            Review claims awaiting Finance approval and inspect full audit history.
          </p>
        </div>
      </div>

      {queueError && (
        <div className="error-banner" role="alert">
          {queueError}
        </div>
      )}

      <div className="split-layout">
        <div className="split-list-col ws-card">
          <section className="panel">
            <h2>Pending Finance approval</h2>
            {!claims.length ? (
              <p className="empty-state">No claims waiting for Finance review</p>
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
                      <th>Score</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {claims.map((claim) => (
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
                        <td>{claim.risk_score}</td>
                        <td>{claimStatusLabel(claim.status)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>

        <div className="split-detail-col">
          {!selectedId && !isDetailLoading ? (
            <div className="detail-empty-card">
              Select a claim row on the left to inspect policy checks, approve or reject, and view audit history.
            </div>
          ) : (
            <div className="ws-card">
              <ClaimDetail claim={detail} isLoading={isDetailLoading} error={detailError} />
              <ReviewForm
                claim={detail}
                managerId={user?.id}
                expectedStatus="PENDING_FINANCE"
                blockedReviewerId={detail?.manager_approved_by}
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
