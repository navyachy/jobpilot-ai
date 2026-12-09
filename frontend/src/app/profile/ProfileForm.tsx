"use client";

import { useEffect, useMemo, useState, type FormEvent, type KeyboardEvent } from "react";

import { apiJson } from "@/lib/api";
import {
    emptyVerifiedProfile,
    type EducationItem,
    type ExperienceItem,
    type Profile,
    type SuggestedProfile,
    type VerifiedProfile,
} from "@/lib/types";

import type { PendingSuggestion } from "./ProfileView";

type Details = {
    full_name: string;
    headline: string;
    current_location: string;
    years_experience: string;
    notice_period_days: string;
    timezone: string;
};

type Props = {
    profile: Profile;
    suggestion: PendingSuggestion | null;
    onSaved: (profile: Profile) => void;
};

function detailsFrom(profile: Profile): Details {
    const browserZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const useBrowserZone = !profile.profile_confirmed_at && profile.timezone === "UTC" && browserZone;
    return {
        full_name: profile.full_name ?? "",
        headline: profile.headline ?? "",
        current_location: profile.current_location ?? "",
        years_experience: profile.years_experience?.toString() ?? "",
        notice_period_days: profile.notice_period_days?.toString() ?? "",
        timezone: useBrowserZone ? browserZone : profile.timezone,
    };
}

function profileFrom(profile: Profile): VerifiedProfile {
    return { ...emptyVerifiedProfile(), ...profile.verified_profile };
}

function sameText(a: string, b: string): boolean {
    return a.trim().toLowerCase() === b.trim().toLowerCase();
}

function updateAt<T>(list: T[], index: number, patch: Partial<T>): T[] {
    return list.map((item, i) => (i === index ? { ...item, ...patch } : item));
}

function without<T>(list: T[], index: number): T[] {
    return list.filter((_, i) => i !== index);
}

function timezoneOptions(current: string): string[] {
    let zones: string[] = [];
    try {
        zones = Intl.supportedValuesOf("timeZone");
    } catch {
        zones = [];
    }
    if (!zones.includes("UTC")) zones = ["UTC", ...zones];
    if (!zones.includes(current)) zones = [current, ...zones];
    return zones;
}

function mergeSuggestion(
    current: VerifiedProfile,
    suggestion: SuggestedProfile,
): { merged: VerifiedProfile; added: number } {
    let added = 0;
    const skills = [...current.skills];
    for (const name of suggestion.skills) {
        if (!skills.some((s) => sameText(s.name, name))) {
            skills.push({ name });
            added++;
        }
    }
    const certifications = [...current.certifications];
    for (const name of suggestion.certifications) {
        if (!certifications.some((c) => sameText(c.name, name))) {
            certifications.push({ name });
            added++;
        }
    }
    const languages = [...current.languages];
    for (const language of suggestion.languages) {
        if (!languages.some((l) => sameText(l, language))) {
            languages.push(language);
            added++;
        }
    }
    const experience = [...current.experience];
    for (const item of suggestion.experience) {
        const exists = experience.some(
            (e) => sameText(e.title, item.title) && sameText(e.company, item.company),
        );
        if (!exists) {
            experience.push({ ...item, current: item.current ?? false }); added++;
        }
    }
    const education = [...current.education];
    for (const item of suggestion.education) {
        if (!education.some((e) => sameText(e.institution, item.institution))) {
            education.push(item);
            added++;
        }
    }
    return { merged: { skills, experience, education, certifications, languages }, added };
}

function suggestionNote(added: number, removed: number): string {
    const addedText = `Added ${added} item${added === 1 ? "" : "s"} suggested from your resume.`;
    const removedText =
        removed > 0
            ? ` ${removed} suggested item${removed === 1 ? " was" : "s were"} left out because ${removed === 1 ? "it isn't" : "they aren't"
            } in your resume.`
            : "";
    return `${addedText}${removedText} Check everything below, then click Save profile.`;
}

type ChipEditorProps = {
    id: string;
    label: string;
    values: string[];
    placeholder: string;
    onAdd: (value: string) => void;
    onRemove: (index: number) => void;
};

function ChipEditor({ id, label, values, placeholder, onAdd, onRemove }: ChipEditorProps) {
    const [draft, setDraft] = useState("");

    function add() {
        const value = draft.trim();
        if (value) {
            onAdd(value);
            setDraft("");
        }
    }

    function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
        if (event.key === "Enter") {
            event.preventDefault();
            add();
        }
    }

    return (
        <div>
            <h3 id={`${id}-label`} className="display section-label">{label}</h3>
            {values.length > 0 && (
                <div className="chips">
                    {values.map((value, index) => (
                        <span key={`${value}-${index}`} className="chip">
                            {value}
                            <button type="button" aria-label={`Remove ${value}`} onClick={() => onRemove(index)}>
                                ×
                            </button>
                        </span>
                    ))}
                </div>
            )}
            <div className="chip-input">
                <input
                    aria-labelledby={`${id}-label`}
                    value={draft}
                    placeholder={placeholder}
                    maxLength={120}
                    onChange={(e) => setDraft(e.target.value)}
                    onKeyDown={handleKeyDown}
                />
                <button className="btn btn-quiet btn-small" type="button" onClick={add}>
                    Add
                </button>
            </div>
        </div>
    );
}

export default function ProfileForm({ profile, suggestion, onSaved }: Props) {
    const [details, setDetails] = useState<Details>(() => detailsFrom(profile));
    const [vp, setVp] = useState<VerifiedProfile>(() => profileFrom(profile));
    const [dirty, setDirty] = useState(false);
    const [note, setNote] = useState<string | null>(null);
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState<string | null>(null);
    const [errorText, setErrorText] = useState<string | null>(null);
    const zones = useMemo(() => timezoneOptions(details.timezone), [details.timezone]);

    useEffect(() => {
        if (!suggestion) return;
        const data = suggestion.data;
        const { merged, added } = mergeSuggestion(vp, data);
        setVp(merged);
        setDetails((d) => ({
            ...d,
            headline: d.headline || data.headline,
            years_experience: d.years_experience || (data.total_experience_years?.toString() ?? ""),
        }));
        setNote(suggestionNote(added, data.removed_unsupported));
        setDirty(true);
        setMessage(null);
        // Run only when a new suggestion arrives.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [suggestion?.key]);

    function editDetails(field: keyof Details, value: string) {
        setDetails((d) => ({ ...d, [field]: value }));
        setDirty(true);
    }

    function editVp(change: (current: VerifiedProfile) => VerifiedProfile) {
        setVp(change);
        setDirty(true);
    }

    function setExperience(index: number, patch: Partial<ExperienceItem>) {
        editVp((c) => ({ ...c, experience: updateAt(c.experience, index, patch) }));
    }

    function setEducation(index: number, patch: Partial<EducationItem>) {
        editVp((c) => ({ ...c, education: updateAt(c.education, index, patch) }));
    }

    async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setSaving(true);
        setMessage(null);
        setErrorText(null);
        const payload = {
            full_name: details.full_name,
            headline: details.headline,
            current_location: details.current_location,
            years_experience: details.years_experience === "" ? null : Number(details.years_experience),
            notice_period_days:
                details.notice_period_days === "" ? null : Number(details.notice_period_days),
            timezone: details.timezone,
            verified_profile: {
                ...vp,
                experience: vp.experience.map((e) => ({
                    ...e,
                    highlights: e.highlights.map((h) => h.trim()).filter(Boolean),
                })),
            },
        };
        try {
            const saved = await apiJson<Profile>("/api/profile", {
                method: "PUT",
                body: JSON.stringify(payload),
            });
            onSaved(saved);
            setVp(profileFrom(saved));
            setDetails(detailsFrom(saved));
            setDirty(false);
            setNote(null);
            setMessage("Profile saved. JobPilot will use this for matching.");
        } catch (err) {
            setErrorText(err instanceof Error ? err.message : "Saving failed. Try again.");
        } finally {
            setSaving(false);
        }
    }

    return (
        <section id="profile-form" className="panel" aria-labelledby="profile-heading">
            <div className="card-head">
                <h2 id="profile-heading" className="display">Your profile</h2>
                <span className="small">
                    {profile.profile_confirmed_at
                        ? `Last saved ${new Date(profile.profile_confirmed_at).toLocaleDateString()}`
                        : "Not saved yet"}
                </span>
            </div>

            {note && <p className="banner" role="status">{note}</p>}

            <form onSubmit={handleSubmit}>
                <div className="form-grid">
                    <label className="field">
                        <span>Full name</span>
                        <input autoComplete="name" maxLength={200} value={details.full_name}
                            onChange={(e) => editDetails("full_name", e.target.value)} />
                    </label>
                    <label className="field">
                        <span>Headline</span>
                        <input maxLength={300} placeholder="e.g. Data Analyst" value={details.headline}
                            onChange={(e) => editDetails("headline", e.target.value)} />
                    </label>
                    <label className="field">
                        <span>Current location</span>
                        <input maxLength={200} placeholder="e.g. Bengaluru" value={details.current_location}
                            onChange={(e) => editDetails("current_location", e.target.value)} />
                    </label>
                    <label className="field">
                        <span>Timezone</span>
                        <select value={details.timezone} onChange={(e) => editDetails("timezone", e.target.value)}>
                            {zones.map((zone) => (
                                <option key={zone} value={zone}>{zone}</option>
                            ))}
                        </select>
                    </label>
                    <label className="field">
                        <span>Years of experience</span>
                        <input type="number" min={0} max={70} step={0.5} value={details.years_experience}
                            onChange={(e) => editDetails("years_experience", e.target.value)} />
                    </label>
                    <label className="field">
                        <span>Notice period (days)</span>
                        <input type="number" min={0} max={365} step={1} value={details.notice_period_days}
                            onChange={(e) => editDetails("notice_period_days", e.target.value)} />
                    </label>
                </div>
                <p className="small">Your name is never sent to the AI.</p>

                <ChipEditor
                    id="skills"
                    label="Skills"
                    values={vp.skills.map((s) => s.name)}
                    placeholder="Add a skill, e.g. SQL"
                    onAdd={(name) =>
                        editVp((c) =>
                            c.skills.some((s) => sameText(s.name, name)) ? c : { ...c, skills: [...c.skills, { name }] },
                        )
                    }
                    onRemove={(index) => editVp((c) => ({ ...c, skills: without(c.skills, index) }))}
                />

                <h3 className="display section-label">Experience</h3>
                {vp.experience.map((item, index) => (
                    <div key={item.id ?? `new-experience-${index}`} className="entry">
                        <button type="button" className="text-button entry-remove"
                            onClick={() => editVp((c) => ({ ...c, experience: without(c.experience, index) }))}>
                            Remove
                        </button>
                        <div className="form-grid">
                            <label className="field">
                                <span>Job title</span>
                                <input required maxLength={200} value={item.title}
                                    onChange={(e) => setExperience(index, { title: e.target.value })} />
                            </label>
                            <label className="field">
                                <span>Company</span>
                                <input required maxLength={200} value={item.company}
                                    onChange={(e) => setExperience(index, { company: e.target.value })} />
                            </label>
                            <label className="field">
                                <span>Started</span>
                                <input maxLength={40} placeholder="e.g. Jun 2021" value={item.start}
                                    onChange={(e) => setExperience(index, { start: e.target.value })} />
                            </label>
                            <label className="field">
                                <span>Ended</span>
                                <input maxLength={40} placeholder="e.g. Mar 2024" value={item.end} disabled={item.current}
                                    onChange={(e) => setExperience(index, { end: e.target.value })} />
                            </label>
                        </div>
                        <label className="field-check">
                            <input type="checkbox" checked={item.current}
                                onChange={(e) => setExperience(index, { current: e.target.checked, end: e.target.checked ? "" : item.end })} />
                            I work here now
                        </label>
                        <label className="field">
                            <span>Key achievements (one per line)</span>
                            <textarea value={item.highlights.join("\n")}
                                onChange={(e) => setExperience(index, { highlights: e.target.value.split("\n") })} />
                        </label>
                    </div>
                ))}
                <button type="button" className="btn btn-quiet btn-small"
                    onClick={() =>
                        editVp((c) => ({
                            ...c,
                            experience: [
                                ...c.experience,
                                { title: "", company: "", start: "", end: "", current: false, highlights: [] },
                            ],
                        }))
                    }>
                    Add experience
                </button>

                <h3 className="display section-label">Education</h3>
                {vp.education.map((item, index) => (
                    <div key={item.id ?? `new-education-${index}`} className="entry">
                        <button type="button" className="text-button entry-remove"
                            onClick={() => editVp((c) => ({ ...c, education: without(c.education, index) }))}>
                            Remove
                        </button>
                        <div className="form-grid">
                            <label className="field">
                                <span>Institution</span>
                                <input required maxLength={200} value={item.institution}
                                    onChange={(e) => setEducation(index, { institution: e.target.value })} />
                            </label>
                            <label className="field">
                                <span>Degree</span>
                                <input maxLength={200} placeholder="e.g. B.Com" value={item.degree}
                                    onChange={(e) => setEducation(index, { degree: e.target.value })} />
                            </label>
                            <label className="field">
                                <span>Field of study</span>
                                <input maxLength={200} value={item.field}
                                    onChange={(e) => setEducation(index, { field: e.target.value })} />
                            </label>
                            <label className="field">
                                <span>Year finished</span>
                                <input maxLength={10} placeholder="e.g. 2020" value={item.end_year}
                                    onChange={(e) => setEducation(index, { end_year: e.target.value })} />
                            </label>
                        </div>
                    </div>
                ))}
                <button type="button" className="btn btn-quiet btn-small"
                    onClick={() =>
                        editVp((c) => ({
                            ...c,
                            education: [...c.education, { institution: "", degree: "", field: "", end_year: "" }],
                        }))
                    }>
                    Add education
                </button>

                <ChipEditor
                    id="certifications"
                    label="Certifications"
                    values={vp.certifications.map((c) => c.name)}
                    placeholder="Add a certification"
                    onAdd={(name) =>
                        editVp((c) =>
                            c.certifications.some((x) => sameText(x.name, name))
                                ? c
                                : { ...c, certifications: [...c.certifications, { name }] },
                        )
                    }
                    onRemove={(index) => editVp((c) => ({ ...c, certifications: without(c.certifications, index) }))}
                />

                <ChipEditor
                    id="languages"
                    label="Languages"
                    values={vp.languages}
                    placeholder="Add a language, e.g. Hindi"
                    onAdd={(language) =>
                        editVp((c) =>
                            c.languages.some((l) => sameText(l, language))
                                ? c
                                : { ...c, languages: [...c.languages, language] },
                        )
                    }
                    onRemove={(index) => editVp((c) => ({ ...c, languages: without(c.languages, index) }))}
                />

                <div className="save-bar">
                    <span className="small">
                        {dirty
                            ? "You have unsaved changes."
                            : profile.profile_confirmed_at
                                ? "All changes saved."
                                : "Review your details, then save."}
                    </span>
                    <button className="btn" type="submit" disabled={saving}>
                        {saving ? "Saving" : "Save profile"}
                    </button>
                </div>

                {message && <p className="notice notice-ok" role="status">{message}</p>}
                {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
            </form>
        </section>
    );
}