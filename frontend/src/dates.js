export const LATE_AFTER_DAYS = 30;
export const MAX_CLAIM_AGE_DAYS = 60;

const MS_PER_DAY = 24 * 60 * 60 * 1000;

export function todayIst() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());

  const year = parts.find((part) => part.type === "year")?.value;
  const month = parts.find((part) => part.type === "month")?.value;
  const day = parts.find((part) => part.type === "day")?.value;
  return `${year}-${month}-${day}`;
}

function parseIsoDateToUtcMs(isoDate) {
  if (typeof isoDate !== "string") {
    return null;
  }
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate.trim());
  if (!match) {
    return null;
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const ms = Date.UTC(year, month - 1, day);
  const check = new Date(ms);
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month - 1 ||
    check.getUTCDate() !== day
  ) {
    return null;
  }
  return ms;
}

export function daysBetween(olderIsoDate, newerIsoDate) {
  const older = parseIsoDateToUtcMs(olderIsoDate);
  const newer = parseIsoDateToUtcMs(newerIsoDate);
  if (older === null || newer === null) {
    return null;
  }
  return Math.round((newer - older) / MS_PER_DAY);
}

export function addDays(isoDate, days) {
  const base = parseIsoDateToUtcMs(isoDate);
  if (base === null) {
    return "";
  }
  const target = new Date(base + days * MS_PER_DAY);
  const year = String(target.getUTCFullYear());
  const month = String(target.getUTCMonth() + 1).padStart(2, "0");
  const day = String(target.getUTCDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function evaluateExpenseDate(expenseDate, today = todayIst()) {
  if (!expenseDate) {
    return { ageDays: null, error: "", warning: "" };
  }
  const ageDays = daysBetween(expenseDate, today);
  if (ageDays === null) {
    return { ageDays: null, error: "", warning: "" };
  }
  if (ageDays < 0) {
    return {
      ageDays,
      error: "Expense date cannot be in the future",
      warning: "",
    };
  }
  if (ageDays > MAX_CLAIM_AGE_DAYS) {
    return {
      ageDays,
      error: `Expense date is more than ${MAX_CLAIM_AGE_DAYS} days old`,
      warning: "",
    };
  }
  if (ageDays > LATE_AFTER_DAYS) {
    return {
      ageDays,
      error: "",
      warning: `This expense is ${ageDays} days old. Claims older than ${LATE_AFTER_DAYS} days are flagged as late submissions.`,
    };
  }
  return { ageDays, error: "", warning: "" };
}
