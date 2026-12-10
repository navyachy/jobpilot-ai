"use client";

import { ensureInitialized } from "@/lib/api";

import Link from "next/link";
import { useEffect, useState, type CSSProperties } from "react";

import AppHeader from "@/components/AppHeader";
import { apiJson } from "@/lib/api";
import { STATUS_LABELS, formatDate, todayLocal } from "@/lib/format";
import type { ApplicationStatus, ApplicationSummary } from "@/lib/jobTypes";

const SECTIONS: { title: string; statuses: ApplicationStatus[] }[] = [
  { title: "Preparing", statuses: ["preparing"] },
  { title: "Applied", statuses: ["applied"] },
  { title: "In process", statuses: ["assessment", "interview"] },
  { title: "Offers", statuses: ["offer"] },
  { title: "Closed", statuses: ["rejected", "withdrawn"] },
];

const FOLLOW_UP_STATUSES: ApplicationStatus[] = ["applied", "assessment", "interview"];

function ApplicationCard({ app, due, index }: { app: ApplicationSummary; due: boolean; index: number }) {
  return (
    <li className={`job-card status-${app.status}`} style={{ "--i": Math.min(index, 12) } as CSSProperties}>
      <div className="job-main">
        <Link href={`/applications/${app.id}`} className="job-title">
          {app.job_title}
        </Link>
        <p className="job-company">
          {app.job_company}
          {app.job_location ? `, ${app.job_location}` : ""}
        </p>
        <div className="job-meta">
          <span className={`badge status-badge status-${app.status}`}>{STATUS_LABELS[app.status]}</span>
          {app.applied_on && <span>Applied {formatDate(app.applied_on)}</span>}
          {app.next_follow_up_on && (
            <span className={due ? "due" : undefined}>
              {due ? "Follow up now" : `Follow up ${formatDate(app.next_follow_up_on)}`}
            </span>
          )}
        </div>
      </div>
      <Link className="btn btn-quiet btn-small" href={`/applications/${app.id}`}>
        Open
      </Link>
    </li>
  );
}

export default function ApplicationsView({ email }: { email: string }) {
  const [apps, setApps] = useState<ApplicationSummary[] | null>(null);
  const [errorText, setErrorText] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await ensureInitialized();
        const loaded = await apiJson<ApplicationSummary[]>("/api/applications");
        if (active) setApps(loaded);
      } catch (err) {
        if (active) setErrorText(err instanceof Error ? err.message : "Your applications didn't load.");
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const today = todayLocal();
  const isDue = (app: ApplicationSummary) =>
    app.next_follow_up_on !== null &&
    app.next_follow_up_on <= today &&
    FOLLOW_UP_STATUSES.includes(app.status);
  const due = (apps ?? []).filter(isDue);

  return (
    <div className="shell">
      <AppHeader email={email} />

      <section className="page-head">
        <h1 className="display page-title">Applications.</h1>
        <p className="dash-sub">Every job you&apos;re applying to, and what to do next.</p>
      </section>

      {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
      {apps === null && !errorText && (
        <p className="dash-sub" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Loading your applications
        </p>
      )}

      {apps !== null && apps.length === 0 && (
        <div className="panel empty-state" style={{ marginTop: "2rem" }}>
          <p>
            No applications yet. Open a job you like and click <strong>Start application</strong>.
          </p>
          <Link className="btn" href="/jobs">
            Go to Jobs
          </Link>
        </div>
      )}

      {due.length > 0 && (
        <section className="job-group" aria-label="Follow up today">
          <div className="group-head">
            <h2 className="display">Follow up today</h2>
            <span className="small">
              Open each one, follow up yourself, then update the date or status.
            </span>
          </div>
          <ol className="job-list">
            {due.map((app, index) => (
              <ApplicationCard key={app.id} app={app} due index={index} />
            ))}
          </ol>
        </section>
      )}

      {SECTIONS.map((section) => {
        const items = (apps ?? []).filter((a) => section.statuses.includes(a.status));
        if (items.length === 0) return null;
        return (
          <section key={section.title} className="job-group" aria-label={section.title}>
            <div className="group-head">
              <h2 className="display">{section.title}</h2>
              <span className="small">{items.length}</span>
            </div>
            <ol className="job-list">
              {items.map((app, index) => (
                <ApplicationCard key={app.id} app={app} due={isDue(app)} index={index} />
              ))}
            </ol>
          </section>
        );
      })}
    </div>
  );
}