export type JobDecision = "undecided" | "saved" | "rejected";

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
};

export type JobDetail = JobSummary & {
  description: string;
  source_url: string | null;
  rejection_reason: string | null;
  updated_at: string;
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