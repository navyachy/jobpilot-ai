"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import AppHeader from "@/components/AppHeader";
import { ApiError, apiJson } from "@/lib/api";
import { SOURCE_LABELS, formatSalary, timeAgo } from "@/lib/format";
import type { JobDecision, JobDetail } from "@/lib/jobTypes";

const DECISION_MESSAGES: Record<JobDecision, string> = {
  saved: "Saved. You'll find it under Saved on the Jobs page.",
  rejected: "Marked as not for you.",
  undecided: "Moved back to To review.",
};

export default function JobDetailView({ email, jobId }: { email: string; jobId: string }) {
  const router = useRouter();
  const [job, setJob] = useState<JobDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);
  const path = `/api/jobs/${encodeURIComponent(jobId)}`;

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await apiJson("/api/me/initialize", { method: "POST" });
        const loaded = await apiJson<JobDetail>(path);
        if (active) setJob(loaded);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && (err.status === 404 || err.status === 422)) {
          setNotFound(true);
        } else {
          setErrorText(err instanceof Error ? err.message : "This job didn't load.");
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [path]);

  async function act(action: () => Promise<void>) {
    setBusy(true);
    setMessage(null);
    setErrorText(null);
    try {
      await action();
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "That didn't work. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const decide = (decision: JobDecision, rejectionReason?: string) =>
    act(async () => {
      const updated = await apiJson<JobDetail>(`${path}/decision`, {
        method: "PATCH",
        body: JSON.stringify({ decision, rejection_reason: rejectionReason ?? null }),
      });
      setJob(updated);
      setRejecting(false);
      setReason("");
      setMessage(DECISION_MESSAGES[decision]);
    });

  const clearDuplicate = () =>
    act(async () => {
      setJob(await apiJson<JobDetail>(`${path}/duplicate-flag`, { method: "DELETE" }));
      setMessage("Got it. This job is no longer flagged as a duplicate.");
    });

  const remove = () => {
    if (!window.confirm("Delete this job? This can't be undone.")) return;
    void act(async () => {
      await apiJson(path, { method: "DELETE" });
      router.push("/jobs");
    });
  };

  const salary = job ? formatSalary(job) : null;

  return (
    <div className="shell">
      <AppHeader email={email} />
      <p className="back-link">
        <Link href="/jobs">&larr; Back to jobs</Link>
      </p>

      {notFound && (
        <section className="panel" style={{ marginTop: "2rem" }}>
          <h1 className="display">Job not found.</h1>
          <p className="small">It may have been deleted, or the link is wrong.</p>
        </section>
      )}

      {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}

      {!job && !notFound && !errorText && (
        <p className="dash-sub" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Loading the job
        </p>
      )}

      {job && (
        <>
          <section className="page-head">
            <h1 className="display job-detail-title">{job.title}</h1>
            <p className="dash-sub">
              {job.company}
              {job.location ? `, ${job.location}` : ""}
            </p>
            <div className="job-meta" style={{ marginTop: "0.75rem" }}>
              {salary && <span>{salary}</span>}
              <span>
                {job.posted_at ? `Posted ${timeAgo(job.posted_at)}` : `Added ${timeAgo(job.created_at)}`}
              </span>
              <span className="badge">
                {SOURCE_LABELS[job.source_kind] ?? job.source_name ?? job.source_kind}
              </span>
              {job.decision === "saved" && <span className="badge badge-ok">Saved</span>}
              {job.decision === "rejected" && <span className="badge">Passed</span>}
            </div>
          </section>

          {message && <p className="notice notice-ok" role="status">{message}</p>}

          {job.duplicate_of_job_id && (
            <p className="banner" style={{ marginTop: "1rem" }}>
              This looks like the same job as{" "}
              <Link href={`/jobs/${job.duplicate_of_job_id}`}>another one in your list</Link>. Both
              are kept so nothing is lost.{" "}
              <button className="text-button" type="button" disabled={busy} onClick={clearDuplicate}>
                {"It's a different job"}
              </button>
            </p>
          )}

          <div className="detail-grid">
            <section className="panel" aria-labelledby="description-heading">
              <h2 id="description-heading" className="display">Description</h2>
              {job.description_is_partial && (
                <p className="small">
                  This source shares only part of the description.{" "}
                  {job.source_url && (
                    <a href={job.source_url} target="_blank" rel="noopener noreferrer">
                      Read the full listing
                    </a>
                  )}
                </p>
              )}
              <div className="job-description">{job.description}</div>
            </section>

            <aside className="stack-tight">
              <section className="panel" aria-labelledby="decision-heading">
                <h2 id="decision-heading" className="display">Your decision</h2>
                {rejecting ? (
                  <>
                    <label className="field">
                      <span>Why not? (optional, helps you remember)</span>
                      <input maxLength={1000} placeholder="e.g. Too far from home" value={reason}
                        onChange={(e) => setReason(e.target.value)} />
                    </label>
                    <div className="row">
                      <button className="btn btn-small" type="button" disabled={busy}
                        onClick={() => decide("rejected", reason)}>
                        Confirm
                      </button>
                      <button className="text-button" type="button" onClick={() => setRejecting(false)}>
                        Cancel
                      </button>
                    </div>
                  </>
                ) : (
                  <div className="row">
                    {job.decision !== "saved" && (
                      <button className="btn btn-small" type="button" disabled={busy}
                        onClick={() => decide("saved")}>
                        Save
                      </button>
                    )}
                    {job.decision !== "rejected" && (
                      <button className="btn btn-quiet btn-small" type="button" disabled={busy}
                        onClick={() => setRejecting(true)}>
                        Not for me
                      </button>
                    )}
                    {job.decision !== "undecided" && (
                      <button className="text-button" type="button" disabled={busy}
                        onClick={() => decide("undecided")}>
                        Back to review
                      </button>
                    )}
                  </div>
                )}
                {job.decision === "rejected" && job.rejection_reason && (
                  <p className="small">Your reason: {job.rejection_reason}</p>
                )}
              </section>

              {job.source_url && (
                <section className="panel" aria-labelledby="listing-heading">
                  <h2 id="listing-heading" className="display">Apply</h2>
                  <p className="small">
                    Opens the original listing. JobPilot never applies for you.
                  </p>
                  <a className="btn" href={job.source_url} target="_blank" rel="noopener noreferrer">
                    Open listing
                  </a>
                </section>
              )}

              <section className="panel" aria-labelledby="fit-heading">
                <h2 id="fit-heading" className="display">How well it fits</h2>
                <p className="small">
                  Matching this job against your profile and preferences is the next feature being built.
                </p>
              </section>

              {job.source_kind === "manual" && (
                <button className="text-button danger" type="button" disabled={busy} onClick={remove}>
                  Delete this job
                </button>
              )}
            </aside>
          </div>
        </>
      )}
    </div>
  );
}