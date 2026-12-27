import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  ApiError,
  getClaim,
  listClaims,
  logout,
  parseReceiptFile,
  submitClaim,
} from "../api/client";
import { clearSession, loadSession } from "../auth/session";
import ClaimDetail from "../components/ClaimDetail";
import ClaimList from "../components/ClaimList";
import ClaimSubmitForm from "../components/ClaimSubmitForm";
import NotificationsPanel from "../components/NotificationsPanel";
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

export default function EmployeeHome() {
  const navigate = useNavigate();
  const user = loadSession();
  const [claims, setClaims] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [listError, setListError] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [submitResult, setSubmitResult] = useState(null);
  const [parseWarning, setParseWarning] = useState("");
  const [receiptId, setReceiptId] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isParsing, setIsParsing] = useState(false);
  const [isDetailLoading, setIsDetailLoading] = useState(false);
  const [notificationRefresh, setNotificationRefresh] = useState(0);

  async function loadClaims() {
    if (!user?.id) {
      return;
    }
    try {
      const rows = await listClaims(user.id, user.id);
      setClaims(Array.isArray(rows) ? rows : []);
      setListError("");
    } catch (err) {
      setListError(errorMessage(err));
    }
  }

  useEffect(() => {
    loadClaims();
  }, [user?.id]);

  async function handleLogout() {
    await logout();
    clearSession();
    navigate("/login", { replace: true });
  }

  async function handleParseResult(loader) {
    setIsParsing(true);
    setSubmitError("");
    setParseWarning("");
    try {
      const parsed = await loader();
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

  async function handleParseFile(file) {
    return handleParseResult(() => parseReceiptFile(user.id, file));
  }

  async function handleSubmitClaim(payload) {
    setIsSubmitting(true);
    setSubmitError("");
    try {
      const created = await submitClaim(user.id, payload);
      setSubmitResult(created);
      setReceiptId(null);
      setParseWarning("");
      await loadClaims();
      await handleSelectClaim(created.id);
      setNotificationRefresh((value) => value + 1);
      return true;
    } catch (err) {
      setSubmitError(errorMessage(err));
      return false;
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleSelectClaim(claimId) {
    setSelectedId(claimId);
    setIsDetailLoading(true);
    setDetailError("");
    try {
      const loaded = await getClaim(claimId, user.id);
      setDetail(loaded);
    } catch (err) {
      setDetail(null);
      setDetailError(errorMessage(err));
    } finally {
      setIsDetailLoading(false);
    }
  }

  return (
    <main className="page-shell employee-shell">
      <section className="card card-wide">
        <div className="page-header">
          <div>
            <span className="badge">EMPLOYEE</span>
            <h1>{user?.name}</h1>
            <p className="subtitle">Upload a receipt, confirm the claim fields, and submit.</p>
          </div>
          <button className="btn btn-secondary btn-inline" type="button" onClick={handleLogout}>
            Log out
          </button>
        </div>

        {listError && (
          <div className="error-banner" role="alert">
            {listError}
          </div>
        )}
        {submitError && (
          <div className="error-banner" role="alert">
            {submitError}
          </div>
        )}
        {submitResult && (
          <div className="success-banner" role="status">
            Claim saved as {claimStatusLabel(submitResult.status)} with score {submitResult.risk_score}.
            {submitResult.status === "FLAGGED_FOR_AUDIT" &&
            submitResult.risk_score === 0 &&
            (!submitResult.flags || submitResult.flags.length === 0)
              ? Number(submitResult.amount) > 1000
                ? ` Manager approval required: claimed amount ${submitResult.currency || "INR"} ${submitResult.amount} exceeds the auto-approval limit of ${submitResult.currency || "INR"} 1000.00.`
                : " Manager approval required: receipt was not successfully verified."
              : ""}
            {submitResult.ai_summary ? ` ${submitResult.ai_summary}` : ""}
          </div>
        )}

        <NotificationsPanel
          refreshKey={notificationRefresh}
          onSelect={handleSelectClaim}
        />
        <ClaimSubmitForm
          employee={user}
          isSubmitting={isSubmitting}
          isParsing={isParsing}
          parseWarning={parseWarning}
          receiptId={receiptId}
          onParseFile={handleParseFile}
          onSubmitClaim={handleSubmitClaim}
        />
        <ClaimList claims={claims} selectedId={selectedId} onSelect={handleSelectClaim} />
        <ClaimDetail claim={detail} isLoading={isDetailLoading} error={detailError} />
      </section>
    </main>
  );
}
