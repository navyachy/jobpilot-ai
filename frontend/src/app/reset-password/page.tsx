"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { createClient } from "@/lib/supabase/client";

export default function ResetPasswordPage() {
    const router = useRouter();
    const [password, setPassword] = useState("");
    const [busy, setBusy] = useState(false);
    const [errorText, setErrorText] = useState<string | null>(null);

    async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setBusy(true);
        setErrorText(null);
        const { error } = await createClient().auth.updateUser({ password });
        setBusy(false);
        if (error) {
            setErrorText(error.message);
            return;
        }
        router.push("/dashboard");
        router.refresh();
    }

    return (
        <div className="auth">
            <aside className="auth-side">
                <Link href="/" className="wordmark">
                    <span className="wordmark-mark" aria-hidden="true" />
                    JobPilot
                </Link>
                <h1 className="display auth-title">Choose a new password.</h1>
            </aside>

            <main className="auth-main">
                <form className="auth-form" onSubmit={handleSubmit}>
                    <label className="field">
                        <span>New password</span>
                        <input
                            type="password"
                            required
                            minLength={8}
                            autoComplete="new-password"
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                        />
                        <small className="hint">At least 8 characters.</small>
                    </label>
                    <button className="btn btn-block" type="submit" disabled={busy}>
                        {busy ? "Saving" : "Save password"}
                    </button>
                    {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
                </form>
            </main>
        </div>
    );
}