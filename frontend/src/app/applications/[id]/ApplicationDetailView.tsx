"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";

import AppHeader from "@/components/AppHeader";
import { ApiError, apiJson } from "@/lib/api";
import { STATUS_LABELS } from "@/lib/format";
import type { ApplicationDetail, ApplicationEvent, ApplicationStatus } from "@/lib/jobTypes";

const PATH: ApplicationStatus[] = ["preparing", "applied", "assessment", "interview", "offer"];

function describeEvent(event: ApplicationEvent): string {
  if (event.event_type === "created") return "Started the application";
  if (event.event_type === "status_changed") {
    const from = event.from_status ? STATUS_LABELS[event.from_status] : "start";
    const to = event.to_status ? STATUS_LABELS[event.to_status] : "unknown";
    return `Moved from ${from} to ${to}`;
  }
  return "Added a note";
}

function when(iso: string): string {
  return new Date(iso).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function ApplicationDetailView({
  email,
  applicationId,
}: {
  email: string;
  applicationId: string;
}) {
  const [app, setApp] = useState<ApplicationDetail | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [notes, setNotes] = useState("");
  const [appliedOn, setAppliedOn] = useState("");
  const [followUp, setFollowUp] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);
  const path = `/api/applications/${encodeURIComponent(applicationId)}`;

  function show(loaded: ApplicationDetail) {
    setApp(loaded);
    setNotes(loaded.notes ?? "");
    setAppliedOn(loaded.applied_on ?? "");
    setFollowUp(loaded.next_follow_up_on ?? "");
  }

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await apiJson("/api/me/initialize", { method: "POST" });
        const loaded = await apiJson<ApplicationDetail>(path);
        if (active) show(loaded);
      } catch (err) {
        if (!active) return;
        if (err instanceof ApiError && (err.status === 404 || err.status === 422)) {
          setNotFound(true);
        } else {
          setErrorText(err instanceof Error ? err.message : "This application didn't load.");
        }
      }
    })();
    return () => {
      active = false;
    };
  }, [path]);

  async function save(changes: Record<string, unknown>, note: string) {
    setBusy(true);
    setMessage(null);
    setErrorText(null);
    try {
      show(await apiJson<ApplicationDetail>(path, { method: "PATCH", body: JSON.stringify(changes) }));
      setMessage(note);
    } catch (err) {
      setErrorText(err instanceof Error ? err.message : "That didn't save. Try again.");
    } finally {
      setBusy(false);
    }
  }

  function setStatus(status: ApplicationStatus) {
    const extra =
      status === "applied" ? " A follow-up reminder is set for a week from the applied date." : "";
    void save({ status }, `Moved to ${STATUS_LABELS[status]}.${extra}`);
  }

  function saveDetails(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void save(
      {
        notes: notes.trim() ? notes : null,
        applied_on: appliedOn || null,
        next_follow_up_on: followUp || null,
      },
      "Details saved.",
    );
  }

  const currentIndex = app ? PATH.indexOf(app.status) : -1;
  const closed = app?.status === "rejected" || app?.status === "withdrawn";

  return (
    <div className="shell">
      <AppHeader email={email} />
      <p className="back-link">
        <Link href="/applications">&larr; Back to applications</Link>
      </p>

      {notFound && (
        <section className="panel" style={{ marginTop: "2rem" }}>
          <h1 className="display">Application not found.</h1>
          <p className="small">It may have been removed, or the link is wrong.</p>
        </section>
      )}
      {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
      {!app && !notFound && !errorText && (
        <p className="dash-sub" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Loading the application
        </p>
      )}

      {app && (
        <>
          <section className="page-head">
            <h1 className="display job-detail-title">{app.job_title}</h1>
            <p className="dash-sub">
              {app.job_company}
              {app.job_location ? `, ${app.job_location}` : ""}
            </p>
            <div className="row" style={{ marginTop: "0.75rem" }}>
              <Link className="btn btn-quiet btn-small" href={`/jobs/${app.job_id}`}>
                View the job
              </Link>
              {app.job_url && (
                <a className="btn btn-quiet btn-small" href={app.job_url} target="_blank" rel="noopener noreferrer">
                  Open listing
                </a>
              )}
            </div>
          </section>

          {message && <p className="notice notice-ok" role="status">{message}</p>}

          <div className="detail-grid">
            <div className="stack-tight">
              <section className="panel" aria-labelledby="status-heading">
                <h2 id="status-heading" className="display">Status</h2>
                {closed && (
                  <p className="banner">
                    This application is closed ({STATUS_LABELS[app.status]}). Pick a stage below to reopen it.
                  </p>
                )}
                <ol className="stepper">
                  {PATH.map((status, index) => (
                    <li key={status}>
                      <button
                        type="button"
                        className={[
                          "step",
                          index < currentIndex ? "done" : "",
                          app.status === status ? "current" : "",
                        ].join(" ")}
                        aria-pressed={app.status === status}
                        disabled={busy}
                        onClick={() => setStatus(status)}
                      >
                        {STATUS_LABELS[status]}
                      </button>
                    </li>
                  ))}
                </ol>
                <div className="row">
                  <button className="text-button" type="button" disabled={busy || app.status === "rejected"}
                    onClick={() => setStatus("rejected")}>
                    They said no
                  </button>
                  <button className="text-button" type="button" disabled={busy || app.status === "withdrawn"}
                    onClick={() => setStatus("withdrawn")}>
                    I withdrew
                  </button>
                </div>
              </section>

              <section className="panel" aria-labelledby="details-heading">
                <h2 id="details-heading" className="display">Details</h2>
                <form onSubmit={saveDetails}>
                  <div className="form-grid">
                    <label className="field">
                      <span>Applied on</span>
                      <input type="date" value={appliedOn} onChange={(e) => setAppliedOn(e.target.value)} />
                    </label>
                    <label className="field">
                      <span>Follow up on</span>
                      <input type="date" value={followUp} onChange={(e) => setFollowUp(e.target.value)} />
                    </label>
                  </div>
                  <p className="small">
                    JobPilot reminds you on the follow-up date. It never sends anything for you.
                  </p>
                  <label className="field">
                    <span>Notes</span>
                    <textarea
                      maxLength={10000}
                      placeholder="Who you spoke to, what they said, what to prepare"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                    />
                  </label>
                  <button className="btn" type="submit" disabled={busy}>
                    {busy ? "Saving" : "Save details"}
                  </button>
                </form>
              </section>

              <section className="panel" aria-labelledby="pack-heading">
                <h2 id="pack-heading" className="display">Application pack</h2>
                <p className="small">
                  A tailored cover letter and answers to likely questions, written only from your
                  confirmed profile, arrive in the next update.
                </p>
              </section>
            </div>

            <aside className="stack-tight">
              <section className="panel" aria-labelledby="history-heading">
                <h2 id="history-heading" className="display">History</h2>
                <ol className="timeline">
                  {[...app.events].reverse().map((event, index) => (
                    <li key={`${event.occurred_at}-${index}`}>
                      {describeEvent(event)}
                      <time dateTime={event.occurred_at}>{when(event.occurred_at)}</time>
                    </li>
                  ))}
                </ol>
              </section>
            </aside>
          </div>
        </>
      )}
    </div>
  );
}