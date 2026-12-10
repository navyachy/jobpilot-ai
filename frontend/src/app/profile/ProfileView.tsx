"use client";

import { ensureInitialized } from "@/lib/api";

import { useCallback, useEffect, useState } from "react";

import AppHeader from "@/components/AppHeader";
import { apiJson } from "@/lib/api";
import type { Profile, ResumeSummary, SuggestedProfile } from "@/lib/types";

import ConsentCard from "./ConsentCard";
import ProfileForm from "./ProfileForm";
import ResumesCard from "./ResumesCard";

export type PendingSuggestion = { data: SuggestedProfile; key: number };

export default function ProfileView({ email }: { email: string }) {
    const [profile, setProfile] = useState<Profile | null>(null);
    const [resumes, setResumes] = useState<ResumeSummary[]>([]);
    const [loadError, setLoadError] = useState<string | null>(null);
    const [suggestion, setSuggestion] = useState<PendingSuggestion | null>(null);

    const reloadResumes = useCallback(async () => {
        setResumes(await apiJson<ResumeSummary[]>("/api/resumes"));
    }, []);

    useEffect(() => {
        let active = true;
        (async () => {
            try {
                await ensureInitialized();
                const [loadedProfile, loadedResumes] = await Promise.all([
                    apiJson<Profile>("/api/profile"),
                    apiJson<ResumeSummary[]>("/api/resumes"),
                ]);
                if (active) {
                    setProfile(loadedProfile);
                    setResumes(loadedResumes);
                }
            } catch (err) {
                if (active) setLoadError(err instanceof Error ? err.message : "unknown error");
            }
        })();
        return () => {
            active = false;
        };
    }, []);

    return (
        <div className="shell">
            <AppHeader email={email} />

            <section className="page-head">
                <h1 className="display page-title">Your profile.</h1>
                <p className="dash-sub">
                    Everything JobPilot uses to find and match jobs comes from what you confirm here.
                </p>
            </section>

            {loadError && (
                <p className="notice notice-error" role="alert">
                    Your profile didn&apos;t load ({loadError}). Reload the page to try again.
                </p>
            )}

            {!profile && !loadError && (
                <p className="dash-sub" role="status">
                    <span className="loading-dot" aria-hidden="true" />
                    Loading your profile
                </p>
            )}

            {profile && (
                <div className="stack">
                    <ConsentCard profile={profile} onChange={setProfile} />
                    <ResumesCard
                        resumes={resumes}
                        aiConsent={profile.ai_consent}
                        onResumesChange={setResumes}
                        reload={reloadResumes}
                        onUseSuggestion={(data) => setSuggestion({ data, key: Date.now() })}
                    />
                    <ProfileForm profile={profile} suggestion={suggestion} onSaved={setProfile} />
                </div>
            )}
        </div>
    );
}