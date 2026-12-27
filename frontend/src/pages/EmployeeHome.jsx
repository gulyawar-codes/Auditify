import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError, getClaim, listClaims } from "../api/client";
import { loadSession } from "../auth/session";
import AppShell from "../components/AppShell";
import ClaimDetail from "../components/ClaimDetail";
import ClaimList from "../components/ClaimList";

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
  const user = loadSession();
  const [claims, setClaims] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [listError, setListError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [isDetailLoading, setIsDetailLoading] = useState(false);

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
    <AppShell queueCount={claims.length}>
      <div className="ws-header">
        <div>
          <h1>My Claims</h1>
          <p className="ws-subtitle">
            Track status across auto-approvals, Manager review, and Finance verification.
          </p>
        </div>
        <Link className="btn btn-inline" to="/submit">
          + Submit Claim
        </Link>
      </div>

      {listError && (
        <div className="error-banner" role="alert">
          {listError}
        </div>
      )}

      <div className="split-layout">
        <div className="split-list-col ws-card">
          <ClaimList claims={claims} selectedId={selectedId} onSelect={handleSelectClaim} />
        </div>

        <div className="split-detail-col">
          {!selectedId && !isDetailLoading ? (
            <div className="detail-empty-card">
              Select a claim on the left to view full details, payable amount, and policy feedback.
            </div>
          ) : (
            <div className="ws-card">
              <ClaimDetail claim={detail} isLoading={isDetailLoading} error={detailError} />
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}
