export type JobDecision = "undecided" | "saved" | "rejected";
export type Eligibility = "eligible" | "ineligible";
export type Fit = "strong" | "stretch" | "weak" | "not_assessed";

export type JobSummary = {
  id: string;
  title: string;
  company: string;
  location: string | null;
  work_mode: string | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  source_name: string | null;
  decision: JobDecision;
  duplicate_of_job_id: string | null;
  created_at: string;
  source_kind: string;
  posted_at: string | null;
  description_is_partial: boolean;
  eligibility: Eligibility | null;
  fit: Fit | null;
  fit_score: number | null;
};

export type Evidence = { ref: string; id: string | null; label: string; text?: string };

export type Assessment = {
  eligibility: Eligibility;
  eligibility_reasons: string[];
  eligibility_notes: string[];
  fit: Fit;
  fit_score: number | null;
  fit_summary: string | null;
  matched: { requirement: string; evidence: Evidence[] }[];
  gaps: {
    requirement: string;
    kind: "surface" | "learn" | "real";
    advice: string;
    evidence: Evidence[];
    unsupported_terms?: string[];
  }[];
  removed_unsupported: number;
  ai_status: "not_requested" | "ready" | "failed";
  assessed_at: string;
};

export type JobDetail = JobSummary & {
  description: string;
  source_url: string | null;
  rejection_reason: string | null;
  updated_at: string;
  assessment: Assessment | null;
  application_id: string | null;
};

export type DiscoveryRun = {
  id: string;
  started_at: string;
  finished_at: string | null;
  status: "running" | "succeeded" | "partial" | "failed";
  query_summary: string | null;
  found_count: number;
  new_count: number;
  error: string | null;
};

export type DiscoveryStatus = {
  last_run: DiscoveryRun | null;
  due: boolean;
  sources: string[];
};

export type RunResult = {
  run_id: string;
  status: "succeeded" | "partial" | "failed";
  found: number;
  new: number;
  already_seen: number;
  excluded: number;
  off_target: number;
  error: string | null;
};

export type MatchingResult = {
  eligibility_checked: number;
  eligible: number;
  ineligible: number;
  fit_assessed: number;
  fit_failed: number;
  remaining: number;
  ai_state: "on" | "off" | "needs_profile";
};

export type ApplicationStatus =
  | "preparing"
  | "applied"
  | "assessment"
  | "interview"
  | "offer"
  | "rejected"
  | "withdrawn";

export type ApplicationSummary = {
  id: string;
  job_id: string;
  status: ApplicationStatus;
  applied_on: string | null;
  notes: string | null;
  next_follow_up_on: string | null;
  created_at: string;
  updated_at: string;
  job_title: string;
  job_company: string;
  job_location: string | null;
  job_url: string | null;
};

export type ApplicationEvent = {
  event_type: string;
  from_status: ApplicationStatus | null;
  to_status: ApplicationStatus | null;
  actor: string;
  occurred_at: string;
};

export type ApplicationDetail = ApplicationSummary & {
  events: ApplicationEvent[];
  created: boolean;
};