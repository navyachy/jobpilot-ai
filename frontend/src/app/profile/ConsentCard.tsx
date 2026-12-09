"use client";

import { useState } from "react";

import { apiJson } from "@/lib/api";
import type { Profile } from "@/lib/types";

type Props = { profile: Profile; onChange: (profile: Profile) => void };

export default function ConsentCard({ profile, onChange }: Props) {
    const [busy, setBusy] = useState(false);
    const [errorText, setErrorText] = useState<string | null>(null);

    async function toggle(next: boolean) {
        setBusy(true);
        setErrorText(null);
        try {
            onChange(
                await apiJson<Profile>("/api/profile/ai-consent", {
                    method: "PUT",
                    body: JSON.stringify({ consent: next }),
                }),
            );
        } catch (err) {
            setErrorText(err instanceof Error ? err.message : "Couldn't update this setting.");
        } finally {
            setBusy(false);
        }
    }

    return (
        <section className="panel" aria-labelledby="ai-heading">
            <div className="card-head">
                <h2 id="ai-heading" className="display">AI assistance</h2>
                <span className={profile.ai_consent ? "badge badge-ok" : "badge"}>
                    {profile.ai_consent ? "On" : "Off"}
                </span>
            </div>

            <label className="toggle">
                <input
                    type="checkbox"
                    role="switch"
                    checked={profile.ai_consent}
                    disabled={busy}
                    onChange={(e) => toggle(e.target.checked)}
                />
                <span>
                    <strong>Let AI read my resumes and suggest my profile</strong>
                </span>
            </label>

            <ul className="small" style={{ marginTop: "1rem" }}>
                <li>Before anything is sent, your name, email, phone number and web links are removed.</li>
                <li>Suggestions are checked against your resume. Anything not in it is left out.</li>
                <li>Nothing goes into your profile until you review it and click Save profile.</li>
                <li>
                    During the free beta, JobPilot uses Google&apos;s free Gemini service, which may use the
                    text it receives to improve Google&apos;s products. You can turn this off at any time.
                </li>
            </ul>

            {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
        </section>
    );
}