"use client";

import { ensureInitialized } from "@/lib/api";

import Link from "next/link";
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type FormEvent,
} from "react";

import AppHeader from "@/components/AppHeader";
import { ApiError, apiJson } from "@/lib/api";
import { FIT_LABELS, SOURCE_LABELS, formatSalary, timeAgo } from "@/lib/format";
import type {
  DiscoveryStatus,
  JobDecision,
  JobDetail,
  JobSummary,
  MatchingResult,
  RunResult,
} from "@/lib/jobTypes";
import { runMatching } from "@/lib/matching";

type Filter = JobDecision | "all";
type GroupKey = "strong" | "stretch" | "not_assessed" | "weak" | "ineligible";

const FILTERS: { value: Filter; label: string }[] = [
  { value: "undecided", label: "To review" },
  { value: "saved", label: "Saved" },
  { value: "rejected", label: "Passed" },
  { value: "all", label: "All" },
];

const GROUPS: { key: GroupKey; title: string; hint: string }[] = [
  { key: "strong", title: "Strong fit", hint: "Apply to these first." },
  { key: "stretch", title: "Stretch fit", hint: "You're close. Open one to see what would close the gap." },
  { key: "not_assessed", title: "Not assessed yet", hint: "" },
  { key: "weak", title: "Weak fit", hint: "Probably not worth your time." },
  { key: "ineligible", title: "Doesn't meet your requirements", hint: "Open one to see exactly why." },
];

function groupOf(job: JobSummary): GroupKey {
  if (job.eligibility === "ineligible") return "ineligible";
  if (job.fit === "strong" || job.fit === "stretch" || job.fit === "weak") return job.fit;
  return "not_assessed";
}

function byScore(a: JobSummary, b: JobSummary): number {
  return (b.fit_score ?? -1) - (a.fit_score ?? -1);
}

function plural(count: number, word: string): string {
  return `${count} ${word}${count === 1 ? "" : "s"}`;
}

function describeRun(result: RunResult): string {
  if (result.status === "failed") {
    return `The job search couldn't finish (${result.error ?? "source unavailable"}). Try again later.`;
  }
  if (result.found === 0) {
    const skipped = result.off_target
      ? ` ${plural(result.off_target, "result")} didn't match your titles.`
      : "";
    return `No matching jobs found this time.${skipped} Try adding similar titles in Preferences (for example "Administration Manager" alongside "Admin Head"), or more cities.`;
  }
  const parts = [`Found ${plural(result.found, "matching job")}`, `${result.new} new`];
  if (result.already_seen) parts.push(`${result.already_seen} already in your list`);
  if (result.excluded) parts.push(`${result.excluded} hidden by your exclusions`);
  if (result.off_target) parts.push(`${plural(result.off_target, "off-target result")} skipped`);
  const note =
    result.status === "partial" ? " Some searches didn't finish; the rest were saved." : "";
  return `${parts.join(", ")}.${note}`;
}

function emptyMessage(filter: Filter, query: string, total: number): string {
  if (query.trim()) return `No jobs match "${query.trim()}".`;
  if (total === 0) {
    return "No jobs yet. Click Find jobs now and JobPilot will search using your preferences and profile.";
  }
  if (filter === "undecided") return "You're all caught up. Nothing new to review.";
  if (filter === "saved") return "Nothing saved yet. Save the jobs you want to apply for.";
  if (filter === "rejected") return "You haven't passed on any jobs.";
  return "No jobs to show.";
}

function FitBadge({ job }: { job: JobSummary }) {
  if (job.eligibility === "ineligible") {
    return <span className="badge">{"Doesn't meet requirements"}</span>;
  }
  if (!job.fit || job.fit === "not_assessed") return null;
  return (
    <span className={`badge fit-${job.fit}`}>
      {FIT_LABELS[job.fit]}
      {job.fit_score !== null ? ` ${job.fit_score}` : ""}
    </span>
  );
}

type CardProps = {
  job: JobSummary;
  index: number;
  busy: boolean;
  onDecide: (job: JobSummary, decision: JobDecision) => void;
};

function JobCard({ job, index, busy, onDecide }: CardProps) {
  const salary = formatSalary(job);
  const when = job.posted_at
    ? `Posted ${timeAgo(job.posted_at)}`
    : `Added ${timeAgo(job.created_at)}`;
  return (
    <li
      className={`job-card decision-${job.decision}`}
      style={{ "--i": Math.min(index, 12) } as CSSProperties}
    >
      <div className="job-main">
        <Link href={`/jobs/${job.id}`} className="job-title">
          {job.title}
        </Link>
        <p className="job-company">
          {job.company}
          {job.location ? `, ${job.location}` : ""}
        </p>
        <div className="job-meta">
          <FitBadge job={job} />
          {salary && <span>{salary}</span>}
          <span>{when}</span>
          <span className="badge">{SOURCE_LABELS[job.source_kind] ?? job.source_name ?? job.source_kind}</span>
          {job.duplicate_of_job_id && <span className="badge badge-warn">Possible duplicate</span>}
          {job.decision === "saved" && <span className="badge badge-ok">Saved</span>}
          {job.decision === "rejected" && <span className="badge">Passed</span>}
        </div>
      </div>
      <div className="job-actions">
        {job.decision !== "saved" && (
          <button className="btn btn-small" type="button" disabled={busy}
            onClick={() => onDecide(job, "saved")}>
            Save
          </button>
        )}
        {job.decision !== "rejected" && (
          <button className="btn btn-quiet btn-small" type="button" disabled={busy}
            onClick={() => onDecide(job, "rejected")}>
            Not for me
          </button>
        )}
        {job.decision !== "undecided" && (
          <button className="text-button" type="button" disabled={busy}
            onClick={() => onDecide(job, "undecided")}>
            Undo
          </button>
        )}
      </div>
    </li>
  );
}

const EMPTY_FORM = { title: "", company: "", location: "", source_url: "", description: "" };

function ManualJobForm({ onAdded }: { onAdded: (job: JobDetail) => Promise<void> }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);
  const [errorText, setErrorText] = useState<string | null>(null);

  function set(field: keyof typeof EMPTY_FORM, value: string) {
    setForm((f) => ({ ...f, [field]: value }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setErrorText(null);
    try {
      const job = await apiJson<JobDetail>("/api/jobs", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setForm(EMPTY_FORM);
      await onAdded(job);
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Adding the job failed.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit}>
      <div className="form-grid">
        <label className="field">
          <span>Job title</span>
          <input required maxLength={300} value={form.title}
            onChange={(e) => set("title", e.target.value)} />
        </label>
        <label className="field">
          <span>Company</span>
          <input required maxLength={300} value={form.company}
            onChange={(e) => set("company", e.target.value)} />
        </label>
        <label className="field">
          <span>Location (optional)</span>
          <input maxLength={200} value={form.location}
            onChange={(e) => set("location", e.target.value)} />
        </label>
        <label className="field">
          <span>Link to the listing (optional)</span>
          <input type="url" maxLength={2048} placeholder="https://" value={form.source_url}
            onChange={(e) => set("source_url", e.target.value)} />
        </label>
      </div>
      <label className="field">
        <span>Job description</span>
        <textarea required maxLength={100000} value={form.description}
          onChange={(e) => set("description", e.target.value)} />
      </label>
      <button className="btn" type="submit" disabled={saving}>
        {saving ? "Adding" : "Add job"}
      </button>
      {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
    </form>
  );
}

export default function JobsView({ email }: { email: string }) {
  const [jobs, setJobs] = useState<JobSummary[] | null>(null);
  const [status, setStatus] = useState<DiscoveryStatus | null>(null);
  const [filter, setFilter] = useState<Filter>("undecided");
  const [query, setQuery] = useState("");
  const [running, setRunning] = useState(false);
  const [clearing, setClearing] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);
  const [needsSetup, setNeedsSetup] = useState(false);
  const [matchingText, setMatchingText] = useState<string | null>(null);
  const [matchingBusy, setMatchingBusy] = useState(false);
  const [aiState, setAiState] = useState<MatchingResult["ai_state"] | null>(null);
  const matchingNow = useRef(false);

  const refresh = useCallback(async () => {
    const [loadedJobs, loadedStatus] = await Promise.all([
      apiJson<JobSummary[]>("/api/jobs"),
      apiJson<DiscoveryStatus>("/api/discovery/status"),
    ]);
    setJobs(loadedJobs);
    setStatus(loadedStatus);
  }, []);

  const match = useCallback(async () => {
    if (matchingNow.current) return;
    matchingNow.current = true;
    setMatchingBusy(true);
    setMatchingText("Checking jobs against your requirements");
    try {
      const { result, assessed } = await runMatching(async (progress, soFar) => {
        setAiState(progress.ai_state);
        if (progress.ai_state === "on" && progress.remaining > 0) {
          setMatchingText(`Matching jobs to your profile: ${soFar} done, ${progress.remaining} to go`);
        }
        setJobs(await apiJson<JobSummary[]>("/api/jobs"));
      });
      if (result.fit_failed > 0) {
        setMatchingText("The AI was busy, so some jobs aren't assessed yet. JobPilot will try again later.");
      } else if (assessed > 0) {
        setMatchingText(`Matched ${plural(assessed, "job")} to your profile.`);
      } else {
        setMatchingText(null);
      }
    } catch (err) {
      setMatchingText(null);
      setErrorText(err instanceof Error ? err.message : "Matching failed. Try again later.");
    } finally {
      matchingNow.current = false;
      setMatchingBusy(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await ensureInitialized();
        if (!active) return;
        await refresh();
        void match();
      } catch (err) {
        if (active) setErrorText(err instanceof Error ? err.message : "Your jobs didn't load.");
      }
    })();
    return () => {
      active = false;
    };
  }, [refresh, match]);

  async function findJobs() {
    setRunning(true);
    setMessage(null);
    setErrorText(null);
    setNeedsSetup(false);
    try {
      const result = await apiJson<RunResult>("/api/discovery/run", { method: "POST" });
      setMessage(describeRun(result));
      setFilter("undecided");
      await refresh();
      void match();
    } catch (err) {
      if (err instanceof ApiError && err.status === 400) setNeedsSetup(true);
      setErrorText(err instanceof Error ? err.message : "The search failed. Try again.");
    } finally {
      setRunning(false);
    }
  }

  async function clearUnreviewed() {
    const ok = window.confirm(
      "Remove all jobs in To review that JobPilot found for you? Saved and passed jobs, and jobs you added yourself, stay. Removed jobs can appear again in future searches if they still match.",
    );
    if (!ok) return;
    setClearing(true);
    setMessage(null);
    setErrorText(null);
    try {
      const result = await apiJson<{ deleted: number }>("/api/jobs/clear-unreviewed", {
        method: "POST",
      });
      setMessage(`${plural(result.deleted, "unreviewed job")} removed.`);
      await refresh();
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Clearing failed. Try again.");
    } finally {
      setClearing(false);
    }
  }

  async function decide(job: JobSummary, decision: JobDecision) {
    setBusyId(job.id);
    setErrorText(null);
    try {
      const updated = await apiJson<JobDetail>(`/api/jobs/${job.id}/decision`, {
        method: "PATCH",
        body: JSON.stringify({ decision }),
      });
      setJobs((list) =>
        list ? list.map((j) => (j.id === job.id ? { ...j, decision: updated.decision } : j)) : list,
      );
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "That didn't save. Try again.");
    } finally {
      setBusyId(null);
    }
  }

  const counts = useMemo(() => {
    const result: Record<Filter, number> = {
      undecided: 0,
      saved: 0,
      rejected: 0,
      all: jobs?.length ?? 0,
    };
    for (const job of jobs ?? []) result[job.decision] += 1;
    return result;
  }, [jobs]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (jobs ?? []).filter(
      (job) =>
        (filter === "all" || job.decision === filter) &&
        (!q || `${job.title} ${job.company} ${job.location ?? ""}`.toLowerCase().includes(q)),
    );
  }, [jobs, filter, query]);

  const lastRun = status?.last_run ?? null;
  const noSources = status !== null && status.sources.length === 0;
  const hasAdzuna = jobs?.some((job) => job.source_kind === "adzuna") ?? false;
  const canClear = (jobs ?? []).some((j) => j.decision === "undecided" && j.source_kind !== "manual");
  const grouped = filter === "undecided" && !query.trim();

  function renderList(items: JobSummary[]) {
    return (
      <ol className="job-list">
        {items.map((job, index) => (
          <JobCard key={job.id} job={job} index={index} busy={busyId === job.id} onDecide={decide} />
        ))}
      </ol>
    );
  }

  return (
    <div className="shell">
      <AppHeader email={email} />

      <section className="page-head jobs-head">
        <div>
          <h1 className="display page-title">Jobs.</h1>
          <p className="dash-sub">
            {lastRun
              ? `Last searched ${timeAgo(lastRun.started_at)}${
                  lastRun.query_summary ? ` for ${lastRun.query_summary}` : ""
                }.`
              : "JobPilot hasn't searched for you yet."}
          </p>
        </div>
        <button className="btn" type="button" onClick={findJobs} disabled={running || noSources}>
          {running ? "Searching" : "Find jobs now"}
        </button>
      </section>

      {running && (
        <p className="dash-sub" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Searching job sources. This takes a few seconds.
        </p>
      )}
      {matchingText && (
        <p className="dash-sub" role="status">
          {matchingBusy && <span className="loading-dot" aria-hidden="true" />}
          {matchingText}
        </p>
      )}
      {message && <p className="notice notice-ok" role="status">{message}</p>}
      {errorText && (
        <p className="notice notice-error" role="alert">
          {errorText} {needsSetup && <Link href="/preferences">Open Preferences</Link>}
        </p>
      )}
      {noSources && (
        <p className="notice notice-error">No job sources are set up on the server yet.</p>
      )}
      {aiState === "off" && (
        <p className="banner">
          Requirement checks are on. <Link href="/profile">Turn on AI assistance</Link> to see how
          well each job fits you.
        </p>
      )}
      {aiState === "needs_profile" && (
        <p className="banner">
          Save your skills and experience on the <Link href="/profile">Profile page</Link> to get
          fit scores.
        </p>
      )}

      <div className="jobs-toolbar">
        <div className="tabs" role="tablist" aria-label="Filter jobs">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              type="button"
              role="tab"
              aria-selected={filter === f.value}
              className="tab"
              onClick={() => setFilter(f.value)}
            >
              {f.label}
              <span className="tab-count">{counts[f.value]}</span>
            </button>
          ))}
        </div>
        <div className="row">
          {filter === "undecided" && canClear && (
            <button className="text-button" type="button" disabled={clearing} onClick={clearUnreviewed}>
              {clearing ? "Clearing" : "Clear unreviewed"}
            </button>
          )}
          <input
            className="search"
            type="search"
            aria-label="Search jobs"
            placeholder="Search title, company or city"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </div>

      {jobs === null && !errorText && (
        <p className="dash-sub" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Loading your jobs
        </p>
      )}

      {jobs !== null && visible.length === 0 && (
        <div className="panel empty-state">
          <p>{emptyMessage(filter, query, jobs.length)}</p>
        </div>
      )}

      {grouped
        ? GROUPS.map((group) => {
            const items = visible.filter((job) => groupOf(job) === group.key).sort(byScore);
            if (items.length === 0) return null;
            if (group.key === "ineligible") {
              return (
                <details key={group.key} className="job-group group-ineligible">
                  <summary>
                    {group.title} ({items.length})
                  </summary>
                  <p className="small">{group.hint}</p>
                  {renderList(items)}
                </details>
              );
            }
            return (
              <section key={group.key} className="job-group" aria-label={group.title}>
                <div className="group-head">
                  <h2 className="display">{group.title}</h2>
                  <span className="small">
                    {plural(items.length, "job")}
                    {group.hint ? `. ${group.hint}` : ""}
                  </span>
                </div>
                {renderList(items)}
              </section>
            );
          })
        : renderList(visible)}

      <details className="panel manual-add">
        <summary>Found a job somewhere else? Add it yourself</summary>
        <ManualJobForm
          onAdded={async (job) => {
            await refresh();
            setFilter("undecided");
            setMessage(
              `"${job.title}" added.${
                job.duplicate_of_job_id
                  ? " It looks like a job you already have, so it's flagged as a possible duplicate."
                  : ""
              }`,
            );
            void match();
          }}
        />
      </details>

      {hasAdzuna && (
        <p className="small attribution">
          Some listings are provided by{" "}
          <a href="https://www.adzuna.in" target="_blank" rel="noopener noreferrer">
            Adzuna
          </a>
          .
        </p>
      )}
    </div>
  );
}