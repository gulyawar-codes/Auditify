import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError, getCurrentUser, parseReceiptFile, submitClaim } from "../api/client";
import { getHomePathForSession, loadSession } from "../auth/session";
import { claimStatusLabel } from "../claimStatus";
import AppShell from "../components/AppShell";
import ClaimDetail from "../components/ClaimDetail";
import ClaimSubmitForm from "../components/ClaimSubmitForm";

function errorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

export default function SubmitClaimPage() {
  const sessionUser = loadSession();
  const [profile, setProfile] = useState(sessionUser);
  const homePath = getHomePathForSession(sessionUser) || "/employee";

  const [submitError, setSubmitError] = useState("");
  const [submitResult, setSubmitResult] = useState(null);
  const [parseWarning, setParseWarning] = useState("");
  const [receiptId, setReceiptId] = useState(null);
  const [isParsing, setIsParsing] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [notificationRefresh, setNotificationRefresh] = useState(0);

  useEffect(() => {
    let cancelled = false;
    getCurrentUser()
      .then((fresh) => {
        if (!cancelled && fresh) {
          setProfile((current) => ({ ...current, ...fresh }));
        }
      })
      .catch(() => {
        // Keep cached session profile on transient errors.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function handleParseFile(file) {
    setIsParsing(true);
    setSubmitError("");
    setParseWarning("");
    try {
      const parsed = await parseReceiptFile(sessionUser.id, file);
      setReceiptId(parsed.receipt_id);
      setParseWarning(parsed.warning || "");
      return parsed;
    } catch (err) {
      setReceiptId(null);
      setSubmitError(errorMessage(err));
      return null;
    } finally {
      setIsParsing(false);
    }
  }

  async function handleSubmitClaim(payload) {
    setIsSubmitting(true);
    setSubmitError("");
    try {
      const created = await submitClaim(sessionUser.id, payload);
      setSubmitResult(created);
      setReceiptId(null);
      setParseWarning("");
      setNotificationRefresh((value) => value + 1);
      return true;
    } catch (err) {
      setSubmitError(errorMessage(err));
      return false;
    } finally {
      setIsSubmitting(false);
    }
  }

  const roles = Array.isArray(profile?.roles) ? profile.roles : [];
  const backLabel = roles.includes("HR_ADMIN")
    ? "Employees"
    : roles.includes("MD")
      ? "Role Requests"
      : roles.includes("FINANCE") || profile?.has_reports
        ? "Review Queue"
        : "My Claims";

  return (
    <AppShell notificationRefreshKey={notificationRefresh}>
      <div className="ws-header">
        <div>
          <h1>Submit a Claim</h1>
          <p className="ws-subtitle">
            Upload a receipt PDF or image. Details are pre-filled automatically for confirmation.
          </p>
        </div>
        <Link className="btn btn-secondary btn-inline" to={homePath}>
          Back to {backLabel}
        </Link>
      </div>

      <div className="submit-page-grid">
        {submitError && (
          <div className="error-banner" role="alert">
            {submitError}
          </div>
        )}
        {submitResult && (
          <div className="success-banner" role="status">
            Claim saved as {claimStatusLabel(submitResult.status)} with score{" "}
            {submitResult.risk_score}.
            {submitResult.status === "PENDING_FINANCE"
              ? " Sent directly to Finance for review (exempt from manager approval)."
              : submitResult.status === "FLAGGED_FOR_AUDIT" &&
                  submitResult.risk_score === 0 &&
                  (!submitResult.flags || submitResult.flags.length === 0)
                ? Number(submitResult.amount) > 1000
                  ? ` Manager approval required: claimed amount ${submitResult.currency || "INR"} ${submitResult.amount} exceeds the auto-approval limit of ${submitResult.currency || "INR"} 1000.00.`
                  : " Manager approval required: receipt was not successfully verified."
                : ""}
            {submitResult.ai_summary ? ` ${submitResult.ai_summary}` : ""}
          </div>
        )}

        <div className="ws-card">
          <ClaimSubmitForm
            employee={profile}
            isSubmitting={isSubmitting}
            isParsing={isParsing}
            parseWarning={parseWarning}
            receiptId={receiptId}
            compactProfile
            onParseFile={handleParseFile}
            onSubmitClaim={handleSubmitClaim}
          />
        </div>

        {submitResult ? (
          <div className="ws-card">
            <ClaimDetail claim={submitResult} isLoading={false} error="" />
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
