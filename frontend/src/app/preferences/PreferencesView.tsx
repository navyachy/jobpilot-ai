"use client";

import { ensureInitialized } from "@/lib/api";

import { useEffect, useState, type FormEvent } from "react";

import AppHeader from "@/components/AppHeader";
import ChipEditor from "@/components/ChipEditor";
import { apiJson } from "@/lib/api";
import type { Preferences, WorkMode } from "@/lib/types";

type ListField =
    | "target_titles"
    | "industries"
    | "locations"
    | "excluded_titles"
    | "excluded_companies"
    | "excluded_keywords";

const WORK_MODES: { value: WorkMode; label: string }[] = [
    { value: "remote", label: "Remote" },
    { value: "hybrid", label: "Hybrid" },
    { value: "onsite", label: "On-site" },
];

const CURRENCIES = ["INR", "USD", "GBP", "EUR", "SGD", "AED"];

function salaryHint(text: string, currency: string, period: string): string | null {
    const amount = Number(text);
    if (text.trim() === "" || Number.isNaN(amount)) return null;
    let formatted: string;
    try {
        formatted = new Intl.NumberFormat("en-IN", {
            style: "currency",
            currency,
            maximumFractionDigits: 0,
        }).format(amount);
    } catch {
        formatted = `${amount} ${currency}`;
    }
    const lpa =
        currency === "INR" && period === "year" && amount >= 100000
            ? ` (${(amount / 100000).toLocaleString("en-IN", { maximumFractionDigits: 1 })} LPA)`
            : "";
    return `${formatted} per ${period}${lpa}`;
}

export default function PreferencesView({ email }: { email: string }) {
    const [prefs, setPrefs] = useState<Preferences | null>(null);
    const [salaryText, setSalaryText] = useState("");
    const [gapText, setGapText] = useState("");
    const [dirty, setDirty] = useState(false);
    const [saving, setSaving] = useState(false);
    const [message, setMessage] = useState<string | null>(null);
    const [errorText, setErrorText] = useState<string | null>(null);
    const [loadError, setLoadError] = useState<string | null>(null);

    function show(loaded: Preferences) {
        setPrefs(loaded);
        setSalaryText(loaded.min_salary?.toString() ?? "");
        setGapText(loaded.max_experience_gap_years?.toString() ?? "");
    }

    useEffect(() => {
        let active = true;
        (async () => {
            try {
                await ensureInitialized();
                const loaded = await apiJson<Preferences>("/api/preferences");
                if (active) show(loaded);
            } catch (err) {
                if (active) setLoadError(err instanceof Error ? err.message : "unknown error");
            }
        })();
        return () => {
            active = false;
        };
    }, []);

    function touched() {
        setDirty(true);
        setMessage(null);
    }

    function edit(patch: Partial<Preferences>) {
        setPrefs((p) => (p ? { ...p, ...patch } : p));
        touched();
    }

    function addTo(field: ListField, value: string) {
        setPrefs((p) => {
            if (!p || p[field].some((v) => v.toLowerCase() === value.toLowerCase())) return p;
            return { ...p, [field]: [...p[field], value] };
        });
        touched();
    }

    function removeFrom(field: ListField, index: number) {
        setPrefs((p) => (p ? { ...p, [field]: p[field].filter((_, i) => i !== index) } : p));
        touched();
    }

    async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!prefs) return;
        setSaving(true);
        setMessage(null);
        setErrorText(null);
        const hasSalary = salaryText.trim() !== "";
        const payload = {
            ...prefs,
            min_salary: hasSalary ? Number(salaryText) : null,
            salary_currency: hasSalary ? (prefs.salary_currency ?? "INR") : prefs.salary_currency,
            max_experience_gap_years: gapText.trim() === "" ? null : Number(gapText),
        };
        try {
            show(await apiJson<Preferences>("/api/preferences", { method: "PUT", body: JSON.stringify(payload) }));
            setDirty(false);
            setMessage("Preferences saved. JobPilot uses them the next time it searches.");
        } catch (err) {
            setErrorText(err instanceof Error ? err.message : "Saving failed. Try again.");
        } finally {
            setSaving(false);
        }
    }

    const currency = prefs?.salary_currency ?? "INR";
    const hint = prefs ? salaryHint(salaryText, currency, prefs.salary_period) : null;

    return (
        <div className="shell">
            <AppHeader email={email} />

            <section className="page-head">
                <h1 className="display page-title">What you&apos;re looking for.</h1>
                <p className="dash-sub">JobPilot searches and filters jobs using these settings.</p>
            </section>

            {loadError && (
                <p className="notice notice-error" role="alert">
                    Your preferences didn&apos;t load ({loadError}). Reload the page to try again.
                </p>
            )}
            {!prefs && !loadError && (
                <p className="dash-sub" role="status">
                    <span className="loading-dot" aria-hidden="true" />
                    Loading your preferences
                </p>
            )}

            {prefs && (
                <form className="stack" onSubmit={handleSubmit}>
                    <section className="panel" aria-labelledby="roles-heading">
                        <h2 id="roles-heading" className="display">The roles you want</h2>
                        <ChipEditor
                            id="titles" label="Target job titles" placeholder="e.g. Data Analyst"
                            hint="JobPilot searches for these. If you leave this empty, it uses your profile headline and past job titles."
                            values={prefs.target_titles}
                            onAdd={(v) => addTo("target_titles", v)}
                            onRemove={(i) => removeFrom("target_titles", i)}
                        />
                        <ChipEditor
                            id="locations" label="Locations" placeholder="e.g. Bengaluru"
                            hint="Cities to search in. If empty, your current location from your profile is used."
                            values={prefs.locations}
                            onAdd={(v) => addTo("locations", v)}
                            onRemove={(i) => removeFrom("locations", i)}
                        />
                        <h3 className="display section-label">Work mode</h3>
                        <div className="check-row">
                            {WORK_MODES.map((mode) => (
                                <label key={mode.value}>
                                    <input
                                        type="checkbox"
                                        checked={prefs.work_modes.includes(mode.value)}
                                        onChange={(e) =>
                                            edit({
                                                work_modes: e.target.checked
                                                    ? [...prefs.work_modes, mode.value]
                                                    : prefs.work_modes.filter((m) => m !== mode.value),
                                            })
                                        }
                                    />
                                    {mode.label}
                                </label>
                            ))}
                        </div>
                        <ChipEditor
                            id="industries" label="Industries" placeholder="e.g. Retail"
                            hint="Optional. Used when matching jobs to you."
                            values={prefs.industries}
                            onAdd={(v) => addTo("industries", v)}
                            onRemove={(i) => removeFrom("industries", i)}
                        />
                    </section>

                    <section className="panel" aria-labelledby="pay-heading">
                        <h2 id="pay-heading" className="display">Pay</h2>
                        <div className="form-grid">
                            <label className="field">
                                <span>Minimum salary</span>
                                <input
                                    type="number" min={0} step={1000} placeholder="e.g. 800000"
                                    value={salaryText}
                                    onChange={(e) => {
                                        setSalaryText(e.target.value);
                                        touched();
                                    }}
                                />
                            </label>
                            <div className="form-grid">
                                <label className="field">
                                    <span>Currency</span>
                                    <select value={currency} onChange={(e) => edit({ salary_currency: e.target.value })}>
                                        {CURRENCIES.map((c) => (
                                            <option key={c} value={c}>{c}</option>
                                        ))}
                                    </select>
                                </label>
                                <label className="field">
                                    <span>Per</span>
                                    <select
                                        value={prefs.salary_period}
                                        onChange={(e) => edit({ salary_period: e.target.value as Preferences["salary_period"] })}
                                    >
                                        <option value="year">Year</option>
                                        <option value="month">Month</option>
                                        <option value="hour">Hour</option>
                                    </select>
                                </label>
                            </div>
                        </div>
                        <p className="small">
                            {hint ? `${hint}.` : "Leave empty if you don't want to filter by salary."} Jobs that don&apos;t                            state a salary are never hidden for that reason alone.
                        </p>
                    </section>

                    <section className="panel" aria-labelledby="never-heading">
                        <h2 id="never-heading" className="display">Never show me</h2>
                        <p className="small">
                            Whole words only: excluding &ldquo;intern&rdquo; won&apos;t hide &ldquo;International&rdquo;.
                        </p>
                        <ChipEditor
                            id="excluded-titles" label="Job titles" placeholder="e.g. Intern"
                            values={prefs.excluded_titles}
                            onAdd={(v) => addTo("excluded_titles", v)}
                            onRemove={(i) => removeFrom("excluded_titles", i)}
                        />
                        <ChipEditor
                            id="excluded-companies" label="Companies" placeholder="e.g. a company you left"
                            values={prefs.excluded_companies}
                            onAdd={(v) => addTo("excluded_companies", v)}
                            onRemove={(i) => removeFrom("excluded_companies", i)}
                        />
                        <ChipEditor
                            id="excluded-keywords" label="Words anywhere in the listing" placeholder="e.g. unpaid"
                            values={prefs.excluded_keywords}
                            onAdd={(v) => addTo("excluded_keywords", v)}
                            onRemove={(i) => removeFrom("excluded_keywords", i)}
                        />
                    </section>

                    <section className="panel" aria-labelledby="matching-heading">
                        <div className="card-head">
                            <h2 id="matching-heading" className="display">Matching</h2>
                            <span className="badge">Only the experience setting is used so far</span>
                        </div>
                        <label className="field">
                            <span>Minimum match quality: {prefs.min_match_threshold}%</span>
                            <input
                                type="range" min={0} max={100} step={5}
                                value={prefs.min_match_threshold}
                                onChange={(e) => edit({ min_match_threshold: Number(e.target.value) })}
                            />
                        </label>
                        <div className="form-grid">
                            <label className="field">
                                <span>Jobs to review per day</span>
                                <input
                                    type="number" min={1} max={500}
                                    value={prefs.daily_review_cap}
                                    onChange={(e) => edit({ daily_review_cap: Number(e.target.value) || 1 })}
                                />
                            </label>
                            <label className="field">
                                <span>Most years of experience I&apos;m missing that I&apos;d still apply for</span>
                                <input
                                    type="number" min={0} max={30} step={0.5} placeholder="e.g. 1"
                                    value={gapText}
                                    onChange={(e) => {
                                        setGapText(e.target.value);
                                        touched();
                                    }}
                                />
                            </label>
                        </div>
                    </section>

                    <div className="save-bar save-bar-page">
                        <span className="small">
                            {dirty ? "You have unsaved changes." : "All changes saved."}
                        </span>
                        <button className="btn" type="submit" disabled={saving}>
                            {saving ? "Saving" : "Save preferences"}
                        </button>
                    </div>

                    {message && <p className="notice notice-ok" role="status">{message}</p>}
                    {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
                </form>
            )}
        </div>
    );
}