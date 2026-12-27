import { categoryLabel } from "../categories";
import { claimStatusLabel } from "../claimStatus";

function formatClaimant(claim) {
  const name = claim.employee_name;
  const parts = [];
  if (claim.employee_code) {
    parts.push(claim.employee_code);
  } else if (claim.employee_id !== undefined && claim.employee_id !== null) {
    parts.push(`#${claim.employee_id}`);
  }
  if (claim.department) {
    parts.push(claim.department);
  }
  if (name && parts.length) {
    return `${name} (${parts.join(" · ")})`;
  }
  return name || parts.join(" · ") || "—";
}

function statusPillClass(status) {
  if (typeof status !== "string" || !status) {
    return "status-pill";
  }
  return `status-pill status-pill-${status.toLowerCase()}`;
}

export default function ClaimDetail({ claim, isLoading, error }) {
  if (isLoading) {
    return (
      <section className="panel">
        <h2>Claim detail</h2>
        <p className="empty-state">Loading claim detail...</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="panel">
        <h2>Claim detail</h2>
        <div className="error-banner" role="alert">
          {error}
        </div>
      </section>
    );
  }

  if (!claim) {
    return (
      <section className="panel">
        <h2>Claim detail</h2>
        <p className="empty-state">Select a claim to see flags and summary.</p>
      </section>
    );
  }

  const flags = Array.isArray(claim.flags) ? claim.flags : [];
  const summary = (claim.ai_summary || "").trim();
  const needsManagerReviewNotice =
    claim.status === "FLAGGED_FOR_AUDIT" &&
    claim.risk_score === 0 &&
    flags.length === 0;
  const managerReviewReason = needsManagerReviewNotice
    ? Number(claim.amount) > 1000
      ? `Manager approval required: claimed amount ${claim.currency} ${claim.amount} exceeds the auto-approval limit of ${claim.currency} 1000.00.`
      : "Manager approval required: receipt was not successfully verified."
    : "";

  return (
    <section className="panel">
      <div className="notifications-header">
        <h2>{claim.id ? `Claim detail — #${claim.id}` : "Claim detail"}</h2>
        {claim.status ? (
          <span className={statusPillClass(claim.status)}>
            {claimStatusLabel(claim.status)}
          </span>
        ) : null}
      </div>
      {managerReviewReason && (
        <div className="warning-banner" role="status">
          {managerReviewReason}
        </div>
      )}
      <dl className="profile-grid">
        <dt>Claim ticket</dt>
        <dd className="mono-label">{claim.id ? `#${claim.id}` : "—"}</dd>
        <dt>Claimant</dt>
        <dd>{formatClaimant(claim)}</dd>
        <dt>Merchant</dt>
        <dd>{claim.merchant}</dd>
        <dt>Date</dt>
        <dd>{claim.expense_date}</dd>
        <dt>Claimed amount</dt>
        <dd>
          {claim.currency} {claim.claimed_amount ?? claim.amount}
        </dd>
        <dt>Payable amount</dt>
        <dd>
          {claim.currency} {claim.payable_amount ?? claim.amount}
          {claim.status === "REJECTED"
            ? " (Claim rejected; no reimbursement is payable.)"
            : ""}
        </dd>
        {claim.reimbursement_reason ? (
          <>
            <dt>Reimbursement reason</dt>
            <dd>{claim.reimbursement_reason}</dd>
          </>
        ) : null}
        <dt>Type</dt>
        <dd>{categoryLabel(claim.category)}</dd>
        <dt>No. of people</dt>
        <dd>{claim.no_of_people || 1}</dd>
        {claim.description ? (
          <>
            <dt>Description</dt>
            <dd>{claim.description}</dd>
          </>
        ) : null}
        <dt>Status</dt>
        <dd>{claimStatusLabel(claim.status)}</dd>
        <dt>Score</dt>
        <dd>{claim.risk_score}</dd>
        <dt>Receipt parse</dt>
        <dd>{claim.parse_status || "PARSED"}</dd>
        {claim.parsed_merchant ? (
          <>
            <dt>Receipt merchant</dt>
            <dd>{claim.parsed_merchant}</dd>
            <dt>Receipt date</dt>
            <dd>{claim.parsed_expense_date}</dd>
            <dt>Receipt amount</dt>
            <dd>
              {claim.currency} {claim.parsed_amount}
            </dd>
            <dt>Receipt type</dt>
            <dd>{categoryLabel(claim.parsed_category)}</dd>
          </>
        ) : null}
        {claim.raw_text ? (
          <>
            <dt>Raw text</dt>
            <dd>{claim.raw_text}</dd>
          </>
        ) : null}
      </dl>

      <h3>Flags</h3>
      {flags.length === 0 ? (
        <p className="empty-state">No flags</p>
      ) : (
        <ul className="flag-list">
          {flags.map((flag) => (
            <li key={`${flag.rule_code}-${flag.message}`}>
              <strong>{flag.rule_code}</strong> · {flag.severity}
              <div>{flag.message}</div>
            </li>
          ))}
        </ul>
      )}

      <h3>Summary</h3>
      <p className={summary ? "summary-text" : "empty-state"}>
        {summary || "No summary"}
      </p>
    </section>
  );
}
