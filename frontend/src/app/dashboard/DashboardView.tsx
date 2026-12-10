"use client";

import { ensureInitialized } from "@/lib/api";

import Link from "next/link";
import { useEffect, useRef, useState, type CSSProperties } from "react";

import AppHeader from "@/components/AppHeader";
import { ApiError, apiJson } from "@/lib/api";
import { formatDate, timeAgo } from "@/lib/format";
import type { ApplicationSummary, DiscoveryStatus, RunResult } from "@/lib/jobTypes";

type Me = { user_id: string; account_state: string; full_name: string | null; timezone: string };
type Summary = { jobs: Record<string, number>; applications: Record<string, number> };
type LoadState =
  | { status: "loading" }
  | { status: "ready"; me: Me; summary: Summary }
  | { status: "error"; message: string };
type SearchState =
  | { kind: "idle" }
  | { kind: "searching" }
  | { kind: "found"; text: string }
  | { kind: "problem"; text: string; setup: boolean };

function greetingFor(hour: number): string {
  if (hour < 5) return "Working late";
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

async function runAutomaticSearch(): Promise<SearchState> {
  try {
    const result = await apiJson<RunResult>("/api/discovery/run", { method: "POST" });
    if (result.status === "failed") {
      return {
        kind: "problem",
        text: "The automatic job search couldn't reach the job sources. Try Find jobs now on the Jobs page later.",
        setup: false,
      };
    }
    return {
      kind: "found",
      text:
        result.new > 0
          ? `${result.new} new job${result.new === 1 ? "" : "s"} found for you.`
          : "No new jobs since the last search.",
    };
  } catch (err) {
    if (err instanceof ApiError && err.status === 429) return { kind: "idle" };
    if (err instanceof ApiError && err.status === 400) {
      return { kind: "problem", text: err.message, setup: true };
    }
    return {
      kind: "problem",
      text: "The automatic job search didn't finish. You can try again from the Jobs page.",
      setup: false,
    };
  }
}

export default function DashboardView({ email }: { email: string }) {
  const [state, setState] = useState<LoadState>({ status: "loading" });
  const [greeting, setGreeting] = useState("Welcome back");
  const [search, setSearch] = useState<SearchState>({ kind: "idle" });
  const [lastSearched, setLastSearched] = useState<string | null>(null);
  const [followUps, setFollowUps] = useState<ApplicationSummary[]>([]);
  const started = useRef(false);

  useEffect(() => {
    // Run once per page load (React runs effects twice in development).
    if (started.current) return;
    started.current = true;
    setGreeting(greetingFor(new Date().getHours()));
    (async () => {
      try {
        const me = (await ensureInitialized()) as Me;
        const [summary, status, due] = await Promise.all([
          apiJson<Summary>("/api/me/summary"),
          apiJson<DiscoveryStatus>("/api/discovery/status"),
          apiJson<ApplicationSummary[]>("/api/applications/follow-ups"),
        ]);
        setState({ status: "ready", me, summary });
        setLastSearched(status.last_run?.started_at ?? null);
        setFollowUps(due);

        if (status.due && status.sources.length > 0) {
          setSearch({ kind: "searching" });
          const outcome = await runAutomaticSearch();
          setSearch(outcome);
          if (outcome.kind === "found") {
            setLastSearched(new Date().toISOString());
            setState({ status: "ready", me, summary: await apiJson<Summary>("/api/me/summary") });
          }
        }
      } catch (err) {
        setState({ status: "error", message: err instanceof Error ? err.message : "unknown error" });
      }
    })();
  }, []);

  return (
    <div className="shell">
      <AppHeader email={email} />

      <section className="dash-head">
        <h1 className="display dash-title">{greeting}.</h1>
        <p className="dash-sub">
          Here is where your job search stands today.
          {lastSearched ? ` Last job search ${timeAgo(lastSearched)}.` : ""}
        </p>
      </section>

      {search.kind === "searching" && (
        <p className="dash-sub" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Searching for new jobs that match you
        </p>
      )}
      {search.kind === "found" && (
        <p className="notice notice-ok" role="status">
          {search.text} <Link href="/jobs">Open Jobs</Link>
        </p>
      )}
      {search.kind === "problem" && (
        <p className="notice notice-error" role="alert">
          {search.text} {search.setup && <Link href="/preferences">Open Preferences</Link>}
        </p>
      )}

      {followUps.length > 0 && (
        <section className="panel follow-panel" aria-labelledby="follow-heading">
          <h2 id="follow-heading" className="display">Follow up today</h2>
          <ul className="follow-list">
            {followUps.map((app) => (
              <li key={app.id}>
                <span>
                  <strong>{app.job_title}</strong> at {app.job_company}
                  {app.next_follow_up_on ? `, due ${formatDate(app.next_follow_up_on)}` : ""}
                </span>
                <Link href={`/applications/${app.id}`}>Open application</Link>
              </li>
            ))}
          </ul>
          <p className="small">JobPilot never sends messages for you. Follow up yourself, then update the application.</p>
        </section>
      )}

      {state.status === "loading" && (
        <p className="dash-sub" role="status">
          <span className="loading-dot" aria-hidden="true" />
          Loading your workspace
        </p>
      )}

      {state.status === "error" && state.message.includes("private beta") && (
        <section className="panel" style={{ marginTop: "1.5rem" }}>
          <h2 className="display">Thanks for your interest.</h2>
          <p>{state.message}</p>
        </section>
      )}

      {state.status === "error" && !state.message.includes("private beta") && (
        <p className="notice notice-error" role="alert">
          Your workspace didn&apos;t load ({state.message}). Reload the page. If it keeps
          happening, sign out and sign in again.
        </p>
      )}

      {state.status === "ready" && <Workspace me={state.me} summary={state.summary} />}
    </div>
  );
}

function Workspace({ me, summary }: { me: Me; summary: Summary }) {
  const jobs = summary.jobs;
  const apps = summary.applications;
  const count = (value: number | undefined) => value ?? 0;

  const legs = [
    { label: "Saved", value: count(jobs.saved) },
    { label: "Preparing", value: count(apps.preparing) },
    { label: "Applied", value: count(apps.applied) },
    { label: "Interviewing", value: count(apps.assessment) + count(apps.interview) },
    { label: "Offers", value: count(apps.offer) },
  ];
  const furthest = legs.reduce((last, leg, i) => (leg.value > 0 ? i : last), -1);
  const toReview = count(jobs.undecided);
  const isEmpty = legs.every((leg) => leg.value === 0);

  return (
    <>
      <section className="route-card" aria-labelledby="route-heading">
        <h2 id="route-heading" className="display">Your route</h2>
        <div className="legs-scroll">
          <ol className="legs">
            {legs.map((leg, i) => (
              <li
                key={leg.label}
                className={[
                  "leg",
                  leg.value > 0 ? "reached" : "empty",
                  i > 0 && i <= furthest ? "flown" : "",
                ].join(" ")}
                style={{ "--i": i } as CSSProperties}
              >
                <span className="leg-count">{leg.value}</span>
                <span className="leg-label">{leg.label}</span>
              </li>
            ))}
          </ol>
        </div>

        {isEmpty && (
          <div className="route-empty">
            <p>
              {toReview > 0
                ? `You have ${toReview} job${toReview === 1 ? "" : "s"} waiting for review. Save the ones you like to plot your first waypoint.`
                : "Your route is empty. JobPilot finds jobs that match your profile and preferences; save the ones you like to plot your first waypoint."}
            </p>
            <Link className="btn" href="/jobs">
              {toReview > 0 ? "Review jobs" : "Find jobs"}
            </Link>
          </div>
        )}
      </section>

      <div className="dash-grid">
        <section className="panel" aria-labelledby="other-heading">
          <h2 id="other-heading" className="display">Other jobs and applications</h2>
          <dl className="stats">
            <div className="stat">
              <dt>Waiting for your decision</dt>
              <dd>{toReview}</dd>
            </div>
            <div className="stat">
              <dt>Jobs you passed on</dt>
              <dd>{count(jobs.rejected)}</dd>
            </div>
            <div className="stat">
              <dt>Closed applications</dt>
              <dd>{count(apps.rejected) + count(apps.withdrawn)}</dd>
            </div>
          </dl>
        </section>

        <section className="panel" aria-labelledby="workspace-heading">
          <h2 id="workspace-heading" className="display">Your workspace</h2>
          <ul className="facts">
            <li>
              <span>Account</span>
              <span className="status-pill">
                {me.account_state === "active" ? "Active" : me.account_state}
              </span>
            </li>
            <li>
              <span>Timezone</span>
              <span>{me.timezone}</span>
            </li>
            <li>
              <span>Visible to</span>
              <span>Only you</span>
            </li>
          </ul>
        </section>
      </div>
    </>
  );
}