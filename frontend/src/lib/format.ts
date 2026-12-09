import type { JobSummary } from "@/lib/jobTypes";

export const SOURCE_LABELS: Record<string, string> = {
  manual: "Added by you",
  adzuna: "Adzuna",
  jooble: "Jooble",
  greenhouse: "Company careers page",
  lever: "Company careers page",
  ashby: "Company careers page",
};

export const FIT_LABELS: Record<string, string> = {
  strong: "Strong fit",
  stretch: "Stretch fit",
  weak: "Weak fit",
  not_assessed: "Not assessed",
};

export const STATUS_LABELS: Record<string, string> = {
  preparing: "Preparing",
  applied: "Applied",
  assessment: "Assessment",
  interview: "Interview",
  offer: "Offer",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
};

export function timeAgo(iso: string | null): string | null {
  if (!iso) return null;
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return null;
  const minutes = Math.round((Date.now() - then) / 60000);
  // Some sources report times a few hours ahead; treat those as today.
  if (minutes < 0) return "today";
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  const days = Math.round(hours / 24);
  if (days === 1) return "yesterday";
  if (days < 14) return `${days} days ago`;
  const weeks = Math.round(days / 7);
  if (weeks < 9) return `${weeks} weeks ago`;
  return new Date(iso).toLocaleDateString("en-IN");
}

/** "2026-12-09" -> "9 Dec 2026", in the user's own calendar. */
export function formatDate(day: string | null): string | null {
  if (!day) return null;
  const [y, m, d] = day.split("-").map(Number);
  if (!y || !m || !d) return day;
  return new Date(y, m - 1, d).toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/** Today's date as "YYYY-MM-DD" in the browser's timezone. */
export function todayLocal(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

function money(amount: number, currency: string): string {
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `${amount.toLocaleString("en-IN")} ${currency}`;
  }
}

type SalaryFields = Pick<JobSummary, "salary_min" | "salary_max" | "salary_currency" | "salary_period">;

export function formatSalary(job: SalaryFields): string | null {
  const min = job.salary_min;
  const max = job.salary_max;
  if (min === null && max === null) return null;
  const currency = job.salary_currency ?? "INR";
  const per = job.salary_period
    ? job.salary_period === "hour"
      ? " an hour"
      : ` a ${job.salary_period}`
    : "";
  if (min !== null && max !== null && min !== max) {
    return `${money(min, currency)} to ${money(max, currency)}${per}`;
  }
  return `${money((min ?? max) as number, currency)}${per}`;
}