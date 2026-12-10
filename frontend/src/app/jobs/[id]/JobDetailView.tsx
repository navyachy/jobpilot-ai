"use client";

import { ensureInitialized } from "@/lib/api";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import AppHeader from "@/components/AppHeader";
import { ApiError, apiJson } from "@/lib/api";
import { FIT_LABELS, SOURCE_LABELS, formatSalary, timeAgo } from "@/lib/format";
import type { ApplicationDetail, Assessment, Evidence, JobDecision, JobDetail } from "@/lib/jobTypes";
import { runMatching } from "@/lib/matching";

const DECISION_MESSAGES: Record<JobDecision, string> = {
  saved: "Saved. You'll find it under Saved on the Jobs page.",
  rejected: "Marked as not for you.",
  undecided: "Moved back to To review.",
};

const GAP_KINDS: { key: "surface" | "learn" | "real"; title: string; hint: string }[] = [
  {
    key: "surface",
    title: "Show it better",
    hint: "You have related experience. Describe it in the job's terms, truthfully.",
  },
  { key: "learn", title: "Quick to learn", hint: "Tools or skills you could pick up in a few weeks." },
  { key: "real", title: "Real gaps", hint: "Things that take longer. Be honest about these if asked." },
];

function labels(evidence: Evidence[]): string {
  return evidence.map((e) => e.label).join(", ");
}

function FactsUsed({ evidence }: { evidence: Evidence[] }) {
  const withText = evidence.filter((e) => e.text);
  if (withText.length === 0) return null;
  return (
    <details className="facts-used">
      <summary>Your facts used</summary>
      <ul>
        {withText.map((e) => (
          <li key={e.ref}>{e.text}</li>
        ))}
      </ul>
    </details>
  );
}

type FitPanelProps = {
  assessment: Assessment | null;
  checking: boolean;
  onCheck: () => void;
};

function FitPanel({ assessment, checking, onCheck }: FitPanelProps) {
  if (!assessment) {
    return (
      <section className="panel" aria-labelledby="fit-heading">
        <h2 id="fit-heading" className="display">How well it fits</h2>
        <p className="small">This job hasn&apos;t been checked yet.</p>
        <button className="btn btn-small" type="button" disabled={checking} onClick={onCheck}>
          {checking ? "Checking" : "Check fit now"}
        </button>
      </section>
    );
  }
  const a = assessment;
  const removed = a.removed_unsupported;
  return (
    <section className="panel" aria-labelledby="fit-heading">
      <h2 id="fit-heading" className="display">How well it fits</h2>

      {a.eligibility === "ineligible" && (
        <div className="fit-requirements">
          <p className="fit-label fit-label-ineligible">{"Doesn't meet your requirements"}</p>
          <ul>
            {a.eligibility_reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
          <p className="small">
            If this should count, change your <Link href="/preferences">preferences</Link>.
          </p>
        </div>
      )}

      {a.eligibility_notes.length > 0 && (
        <ul className="small">
          {a.eligibility_notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}

      {a.fit !== "not_assessed" ? (
        <>
          <div className="fit-head">
            <span className={`fit-label fit-label-${a.fit}`}>{FIT_LABELS[a.fit]}</span>
            <span className="fit-score">{a.fit_score}</span>
          </div>
          <div className="meter" role="img" aria-label={`Fit score ${a.fit_score ?? 0} out of 100`}>
            <span style={{ width: `${a.fit_score ?? 0}%` }} />
          </div>
          {a.fit_summary && <p>{a.fit_summary}</p>}

          {a.matched.length > 0 && (
            <>
              <h3 className="display section-label">What you already have</h3>
              <ul className="evidence-list">
                {a.matched.map((m) => (
                  <li key={m.requirement}>
                    <strong>{m.requirement}</strong>
                    <span className="small"> Evidence: {labels(m.evidence)}</span>
                  </li>
                ))}
              </ul>
            </>
          )}

          {GAP_KINDS.map((kind) => {
            const items = a.gaps.filter((g) => g.kind === kind.key);
            if (items.length === 0) return null;
            return (
              <div key={kind.key}>
                <h3 className="display section-label">{kind.title}</h3>
                <p className="small">{kind.hint}</p>
                <ul className="gap-list">
                  {items.map((g) => (
                    <li key={g.requirement}>
                      <strong>{g.requirement}</strong>
                      {g.advice ? `: ${g.advice}` : ""}
                      {g.unsupported_terms && g.unsupported_terms.length > 0 && (
                        <span className="claim-flag">
                          Check this: your profile doesn&apos;t say{" "}
                          {g.unsupported_terms.map((t) => `"${t}"`).join(", ")}.
                        </span>
                      )}
                      <FactsUsed evidence={g.evidence} />
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}

          {removed > 0 && (
            <p className="small">
              {removed} AI claim{removed === 1 ? "" : "s"} without evidence from your profile{" "}
              {removed === 1 ? "was" : "were"} left out.
            </p>
          )}
        </>
      ) : (
        a.eligibility === "eligible" && (
          <p className="small">
            {a.ai_status === "failed" ? "The AI was busy last time. " : "Fit isn't assessed yet. "}
            <button className="text-button" type="button" disabled={checking} onClick={onCheck}>
              {checking ? "Checking" : "Check fit now"}
            </button>
          </p>
        )
      )}
    </section>
  );
}

export default function JobDetailView({ email, jobId }: { email: string; jobId: string }) {
  const router = useRouter();
  const [job, setJob] = useState<JobDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);
  const path = `/api/jobs/${encodeURIComponent(jobId)}`;

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await ensureInitialized();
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

  const startApplication = () =>
    act(async () => {
      const application = await apiJson<ApplicationDetail>("/api/applications", {
        method: "POST",
        body: JSON.stringify({ job_id: jobId }),
      });
      router.push(`/applications/${application.id}`);
    });

  async function checkFit() {
    setChecking(true);
    setMessage(null);
    setErrorText(null);
    try {
      const { result } = await runMatching();
      setJob(await apiJson<JobDetail>(path));
      if (result.ai_state === "off") {
        setMessage("Requirements checked. Turn on AI assistance on your Profile page to get a fit assessment.");
      } else if (result.ai_state === "needs_profile") {
        setMessage("Requirements checked. Save your profile to get a fit assessment.");
      } else if (result.fit_failed > 0) {
        setMessage("The AI is busy right now. Try again in a few minutes.");
      }
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "Checking failed. Try again.");
    } finally {
      setChecking(false);
    }
  }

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
            <div className="stack-tight">
              <FitPanel assessment={job.assessment} checking={checking} onCheck={checkFit} />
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
            </div>

            <aside className="stack-tight">
              <section className="panel" aria-labelledby="apply-heading">
                <h2 id="apply-heading" className="display">Apply</h2>
                {job.application_id ? (
                  <>
                    <p className="small">You&apos;ve started an application for this job.</p>
                    <Link className="btn" href={`/applications/${job.application_id}`}>
                      Open application
                    </Link>
                  </>
                ) : (
                  <>
                    <p className="small">
                      Track your progress and follow-ups. JobPilot never applies for you.
                    </p>
                    <button className="btn" type="button" disabled={busy} onClick={startApplication}>
                      Start application
                    </button>
                  </>
                )}
                {job.source_url && (
                  <p style={{ marginTop: "0.75rem" }}>
                    <a className="btn btn-quiet btn-small" href={job.source_url} target="_blank"
                      rel="noopener noreferrer">
                      Open listing
                    </a>
                  </p>
                )}
              </section>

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

              {job.source_kind === "manual" && !job.application_id && (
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