const STATUS_LABELS = {
  SUBMITTED: "Submitted",
  AUTO_APPROVED: "Auto-approved",
  FLAGGED_FOR_AUDIT: "Manager review",
  MANAGER_APPROVED: "Manager approved",
  PENDING_FINANCE: "Pending Finance review",
  FINANCE_APPROVED: "Finance approved",
  REJECTED: "Rejected",
};

export function claimStatusLabel(status) {
  if (typeof status !== "string" || !status) {
    return "";
  }
  return STATUS_LABELS[status] || status;
}
