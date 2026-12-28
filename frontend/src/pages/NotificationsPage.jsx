import { useState } from "react";

import {
  ApiError,
  financeReviewClaim,
  getAuditLog,
  getClaim,
  reviewClaim,
} from "../api/client";
import { loadSession } from "../auth/session";
import AppShell from "../components/AppShell";
import AuditLog from "../components/AuditLog";
import ClaimDetail from "../components/ClaimDetail";
import NotificationsPanel from "../components/NotificationsPanel";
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

export default function NotificationsPage() {
  const user = loadSession();
  const roles = Array.isArray(user?.roles) ? user.roles : [];
  const isFinance = roles.includes("FINANCE");
  const isManager = Boolean(user?.has_reports);
  const canInspectAudit = isFinance || isManager;

  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [auditEntries, setAuditEntries] = useState(null);
  const [detailError, setDetailError] = useState("");
  const [auditError, setAuditError] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [isDetailLoading, setIsDetailLoading] = useState(false);
  const [isAuditLoading, setIsAuditLoading] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [notifCount, setNotifCount] = useState(null);

  async function handleSelectClaim(claimId) {
    if (!claimId || !user?.id) {
      return;
    }
    setSelectedId(claimId);
    setIsDetailLoading(true);
    setDetailError("");
    setReviewError("");

    if (canInspectAudit) {
      setIsAuditLoading(true);
      setAuditError("");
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
      setIsAuditLoading(false);
    } else {
      try {
        const loaded = await getClaim(claimId, user.id);
        setDetail(loaded);
      } catch (err) {
        setDetail(null);
        setDetailError(errorMessage(err));
      }
    }

    setIsDetailLoading(false);
  }

  async function handleReview(decision, note) {
    if (!selectedId || !user?.id) {
      return false;
    }
    setIsReviewing(true);
    setReviewError("");
    try {
      if (isFinance) {
        await financeReviewClaim(selectedId, user.id, decision, note);
      } else {
        await reviewClaim(selectedId, user.id, decision, note);
      }
      await handleSelectClaim(selectedId);
      setRefreshKey((value) => value + 1);
      return true;
    } catch (err) {
      setReviewError(reviewErrorMessage(err));
      return false;
    } finally {
      setIsReviewing(false);
    }
  }

  return (
    <AppShell notificationCount={notifCount} notificationRefreshKey={refreshKey}>
      <div className="ws-header">
        <div>
          <h1>Notifications</h1>
          <p className="ws-subtitle">
            Filter activity alerts by claim status and click any item to inspect details.
          </p>
        </div>
      </div>

      <div className="split-layout">
        <div className="split-list-col ws-card">
          <NotificationsPanel
            refreshKey={refreshKey}
            selectedClaimId={selectedId}
            onSelect={handleSelectClaim}
            onCountChange={setNotifCount}
          />
        </div>

        <div className="split-detail-col">
          {!selectedId && !isDetailLoading ? (
            <div className="detail-empty-card">
              Select a notification on the left to inspect claim details and history here.
            </div>
          ) : (
            <div className="ws-card">
              <ClaimDetail claim={detail} isLoading={isDetailLoading} error={detailError} />
              {canInspectAudit ? (
                <>
                  <ReviewForm
                    claim={detail}
                    managerId={user?.id}
                    expectedStatus={isFinance ? "PENDING_FINANCE" : "FLAGGED_FOR_AUDIT"}
                    blockedReviewerId={isFinance ? detail?.manager_approved_by : undefined}
                    isSubmitting={isReviewing}
                    error={reviewError}
                    onReview={handleReview}
                  />
                  <AuditLog entries={auditEntries} isLoading={isAuditLoading} error={auditError} />
                </>
              ) : null}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
