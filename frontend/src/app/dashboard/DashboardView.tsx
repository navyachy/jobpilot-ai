"use client";

import Link from "next/link";
import { useEffect, useState, type CSSProperties } from "react";
import { useRouter } from "next/navigation";

import { apiFetch } from "@/lib/api";
import { createClient } from "@/lib/supabase/client";

type Me = { user_id: string; account_state: string; full_name: string | null; timezone: string };
type Summary = { jobs: Record<string, number>; applications: Record<string, number> };
type LoadState =
    | { status: "loading" }
    | { status: "ready"; me: Me; summary: Summary }
    | { status: "error"; message: string };

function greetingFor(hour: number): string {
    if (hour < 5) return "Working late";
    if (hour < 12) return "Good morning";
    if (hour < 17) return "Good afternoon";
    return "Good evening";
}

async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await apiFetch(path, init);
    if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
    }
    return (await response.json()) as T;
}

export default function DashboardView({ email }: { email: string }) {
    const router = useRouter();
    const [state, setState] = useState<LoadState>({ status: "loading" });
    const [greeting, setGreeting] = useState("Welcome back");

    useEffect(() => {
        setGreeting(greetingFor(new Date().getHours()));
        let active = true;
        (async () => {
            try {
                const me = await getJson<Me>("/api/me/initialize", { method: "POST" });
                const summary = await getJson<Summary>("/api/me/summary");
                if (active) setState({ status: "ready", me, summary });
            } catch (err) {
                if (active) {
                    setState({ status: "error", message: err instanceof Error ? err.message : "unknown error" });
                }
            }
        })();
        return () => {
            active = false;
        };
    }, []);

    async function signOut() {
        await createClient().auth.signOut();
        router.push("/login");
        router.refresh();
    }

    return (
        <div className="shell">
            <header className="topbar">
                <Link href="/" className="wordmark">
                    <span className="wordmark-mark" aria-hidden="true" />
                    JobPilot
                </Link>
                <div className="user-chip">
                    <span>{email}</span>
                    <button className="btn btn-quiet" type="button" onClick={signOut}>
                        Sign out
                    </button>
                </div>
            </header>

            <section className="dash-head">
                <h1 className="display dash-title">{greeting}.</h1>
                <p className="dash-sub">Here is where your job search stands today.</p>
            </section>

            {state.status === "loading" && (
                <p className="dash-sub" role="status">
                    <span className="loading-dot" aria-hidden="true" />
                    Loading your workspace
                </p>
            )}

            {state.status === "error" && (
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
    const isEmpty = legs.every((leg) => leg.value === 0) && count(jobs.undecided) === 0;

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
                            Your route is empty. Add a job you are considering and JobPilot will check it
                            against your preferences and plot your first waypoint. Job entry is the next
                            feature being built.
                        </p>
                        <button className="btn" type="button" disabled>
                            Add a job
                        </button>
                    </div>
                )}
            </section>

            <div className="dash-grid">
                <section className="panel" aria-labelledby="other-heading">
                    <h2 id="other-heading" className="display">Other jobs and applications</h2>
                    <dl className="stats">
                        <div className="stat">
                            <dt>Waiting for your decision</dt>
                            <dd>{count(jobs.undecided)}</dd>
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