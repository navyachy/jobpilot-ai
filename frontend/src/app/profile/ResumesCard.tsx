"use client";

import { useRef, useState, type FormEvent } from "react";

import { apiJson } from "@/lib/api";
import type { ResumeDetail, ResumeSummary, SuggestedProfile } from "@/lib/types";

const RESUME_LIMIT = 3;

type Props = {
    resumes: ResumeSummary[];
    aiConsent: boolean;
    onResumesChange: (resumes: ResumeSummary[]) => void;
    reload: () => Promise<void>;
    onUseSuggestion: (suggestion: SuggestedProfile) => void;
};

function describeUpload(resume: ResumeDetail): string {
    const base = `"${resume.label}" uploaded.`;
    const truncated = resume.truncated ? " It was very long, so only the first part was kept." : "";
    switch (resume.suggestion_status) {
        case "ready":
            return `${base}${truncated} An AI suggestion is ready: click Use this suggestion to review it.`;
        case "failed":
            return `${base}${truncated} The AI was busy, so there is no suggestion yet. Use Try again in a minute.`;
        default:
            return `${base}${truncated} Fill in your profile below, or turn on AI assistance for a suggestion.`;
    }
}

function StatusBadge({ status }: { status: ResumeSummary["suggestion_status"] }) {
    if (status === "ready") return <span className="badge badge-ok">Suggestion ready</span>;
    if (status === "failed") return <span className="badge badge-warn">AI was busy</span>;
    if (status === "pending") return <span className="badge">AI reading</span>;
    return null;
}

export default function ResumesCard({
    resumes,
    aiConsent,
    onResumesChange,
    reload,
    onUseSuggestion,
}: Props) {
    const fileInput = useRef<HTMLInputElement>(null);
    const [file, setFile] = useState<File | null>(null);
    const [label, setLabel] = useState("");
    const [uploading, setUploading] = useState(false);
    const [busyId, setBusyId] = useState<string | null>(null);
    const [message, setMessage] = useState<string | null>(null);
    const [errorText, setErrorText] = useState<string | null>(null);

    async function run(id: string, action: () => Promise<string>) {
        setBusyId(id);
        setMessage(null);
        setErrorText(null);
        try {
            setMessage(await action());
        } catch (err) {
            setErrorText(err instanceof Error ? err.message : "Something went wrong. Try again.");
        } finally {
            setBusyId(null);
        }
    }

    async function handleUpload(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        if (!file) return;
        setUploading(true);
        setMessage(null);
        setErrorText(null);
        const form = new FormData();
        form.append("file", file);
        if (label.trim()) form.append("label", label.trim());
        try {
            const result = await apiJson<ResumeDetail>("/api/resumes", { method: "POST", body: form });
            setFile(null);
            setLabel("");
            if (fileInput.current) fileInput.current.value = "";
            await reload();
            setMessage(describeUpload(result));
        } catch (err) {
            setErrorText(err instanceof Error ? err.message : "The upload failed. Try again.");
        } finally {
            setUploading(false);
        }
    }

    const makePrimary = (resume: ResumeSummary) =>
        run(resume.id, async () => {
            onResumesChange(
                await apiJson<ResumeSummary[]>(`/api/resumes/${resume.id}/primary`, { method: "PATCH" }),
            );
            return `"${resume.label}" is now your primary resume.`;
        });

    const remove = (resume: ResumeSummary) => {
        if (!window.confirm(`Delete "${resume.label}"? This can't be undone.`)) return;
        void run(resume.id, async () => {
            await apiJson(`/api/resumes/${resume.id}`, { method: "DELETE" });
            await reload();
            return `"${resume.label}" was deleted.`;
        });
    };

    const requestSuggestion = (resume: ResumeSummary) =>
        run(resume.id, async () => {
            const result = await apiJson<ResumeDetail>(`/api/resumes/${resume.id}/suggestion`, {
                method: "POST",
            });
            await reload();
            return result.suggestion_status === "ready"
                ? "Suggestion ready. Click Use this suggestion to review it."
                : "The AI is still busy. Try again in a minute.";
        });

    const useSuggestion = (resume: ResumeSummary) =>
        run(resume.id, async () => {
            const detail = await apiJson<ResumeDetail>(`/api/resumes/${resume.id}`);
            if (!detail.suggested_profile) {
                throw new Error("This resume has no suggestion yet.");
            }
            onUseSuggestion(detail.suggested_profile);
            document.getElementById("profile-form")?.scrollIntoView({ behavior: "smooth", block: "start" });
            return "Suggestion added to the form below. Review it, then click Save profile.";
        });

    const atLimit = resumes.length >= RESUME_LIMIT;

    return (
        <section className="panel" aria-labelledby="resumes-heading">
            <div className="card-head">
                <h2 id="resumes-heading" className="display">Your resumes</h2>
                <span className="small">
                    {resumes.length} of {RESUME_LIMIT}
                </span>
            </div>

            {resumes.length > 0 ? (
                <ul className="resume-list">
                    {resumes.map((resume) => {
                        const busy = busyId === resume.id;
                        const canAskAi =
                            aiConsent &&
                            (resume.suggestion_status === "failed" || resume.suggestion_status === "not_requested");
                        return (
                            <li key={resume.id} className="resume-item">
                                <div>
                                    <div className="resume-name">
                                        <strong>{resume.label}</strong>
                                        {resume.is_primary && <span className="badge badge-primary">Primary</span>}
                                        <StatusBadge status={resume.suggestion_status} />
                                    </div>
                                    <span className="small">
                                        {resume.file_type.toUpperCase()}, {resume.char_count.toLocaleString()} characters
                                    </span>
                                </div>
                                <div className="row">
                                    {resume.suggestion_status === "ready" && (
                                        <button className="btn btn-small" type="button" disabled={busy}
                                            onClick={() => useSuggestion(resume)}>
                                            Use this suggestion
                                        </button>
                                    )}
                                    {canAskAi && (
                                        <button className="btn btn-quiet btn-small" type="button" disabled={busy}
                                            onClick={() => requestSuggestion(resume)}>
                                            {busy ? "Asking the AI" : resume.suggestion_status === "failed" ? "Try again" : "Get AI suggestion"}
                                        </button>
                                    )}
                                    {!resume.is_primary && (
                                        <button className="btn btn-quiet btn-small" type="button" disabled={busy}
                                            onClick={() => makePrimary(resume)}>
                                            Make primary
                                        </button>
                                    )}
                                    <button className="text-button" type="button" disabled={busy}
                                        onClick={() => remove(resume)}>
                                        Delete
                                    </button>
                                </div>
                            </li>
                        );
                    })}
                </ul>
            ) : (
                <p className="small">
                    No resumes yet. Upload one to get started. It&apos;s read once, and only its text is kept.
                </p>
            )}

            {atLimit ? (
                <p className="small">You have 3 resumes, the maximum. Delete one to upload another.</p>
            ) : (
                <form className="upload-row" onSubmit={handleUpload}>
                    <label className="field">
                        <span>Resume file (PDF, Word .docx or .txt, up to 5 MB)</span>
                        <input
                            ref={fileInput}
                            type="file"
                            accept=".pdf,.docx,.txt"
                            required
                            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                        />
                    </label>
                    <label className="field">
                        <span>Name it (optional)</span>
                        <input
                            type="text"
                            maxLength={120}
                            placeholder="e.g. Data analyst resume"
                            value={label}
                            onChange={(e) => setLabel(e.target.value)}
                        />
                    </label>
                    <button className="btn" type="submit" disabled={uploading || !file}>
                        {uploading ? (aiConsent ? "Reading your resume" : "Uploading") : "Upload"}
                    </button>
                </form>
            )}

            {uploading && aiConsent && (
                <p className="small" role="status">
                    <span className="loading-dot" aria-hidden="true" />
                    The AI is reading your resume. This can take up to a minute.
                </p>
            )}
            {message && <p className="notice notice-ok" role="status">{message}</p>}
            {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
        </section>
    );
}