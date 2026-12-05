"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { createClient } from "@/lib/supabase/client";

type Mode = "signin" | "signup" | "reset";

const HEADLINES: Record<Mode, string> = {
    signin: "Welcome back.",
    signup: "Plot your first route.",
    reset: "Reset your password.",
};

const SUBMIT_LABELS: Record<Mode, string> = {
    signin: "Sign in",
    signup: "Create account",
    reset: "Send reset link",
};

export default function LoginPage() {
    const router = useRouter();
    const [mode, setMode] = useState<Mode>("signin");
    const [email, setEmail] = useState("");
    const [password, setPassword] = useState("");
    const [busy, setBusy] = useState(false);
    const [message, setMessage] = useState<string | null>(null);
    const [errorText, setErrorText] = useState<string | null>(null);

    useEffect(() => {
        const params = new URLSearchParams(window.location.search);
        if (params.get("mode") === "signup") setMode("signup");
        if (params.get("error")) {
            setErrorText("That link is invalid or has expired. Request a new one below.");
        }
    }, []);

    function switchMode(next: Mode) {
        setMode(next);
        setMessage(null);
        setErrorText(null);
    }

    async function handleSubmit(event: FormEvent<HTMLFormElement>) {
        event.preventDefault();
        setBusy(true);
        setMessage(null);
        setErrorText(null);
        const supabase = createClient();
        const callbackUrl = `${window.location.origin}/auth/callback`;

        try {
            if (mode === "signin") {
                const { error } = await supabase.auth.signInWithPassword({ email, password });
                if (error) throw error;
                router.push("/dashboard");
                router.refresh();
            } else if (mode === "signup") {
                const { data, error } = await supabase.auth.signUp({
                    email,
                    password,
                    options: { emailRedirectTo: `${callbackUrl}?next=/dashboard` },
                });
                if (error) throw error;
                if (data.session) {
                    router.push("/dashboard");
                    router.refresh();
                } else {
                    setMessage("Account created. Check your email for a confirmation link.");
                }
            } else {
                const { error } = await supabase.auth.resetPasswordForEmail(email, {
                    redirectTo: `${callbackUrl}?next=/reset-password`,
                });
                if (error) throw error;
                setMessage("Reset link sent, if an account exists for that email.");
            }
        } catch (err) {
            setErrorText(err instanceof Error ? err.message : "Something went wrong. Try again.");
        } finally {
            setBusy(false);
        }
    }

    return (
        <div className="auth">
            <aside className="auth-side">
                <Link href="/" className="wordmark">
                    <span className="wordmark-mark" aria-hidden="true" />
                    JobPilot
                </Link>
                <div>
                    <h1 className="display auth-title">{HEADLINES[mode]}</h1>
                    <p className="auth-copy">
                        Your job search, private to your account and always under your control.
                    </p>
                </div>
            </aside>

            <main className="auth-main">
                <div className="auth-form">
                    {mode === "reset" ? (
                        <p className="auth-note">
                            Enter your email and JobPilot will send a link to choose a new password.
                        </p>
                    ) : (
                        <div className="segmented" data-active={mode} role="group" aria-label="Sign in or create an account">
                            <span className="segmented-thumb" aria-hidden="true" />
                            <button type="button" aria-pressed={mode === "signin"} onClick={() => switchMode("signin")}>
                                Sign in
                            </button>
                            <button type="button" aria-pressed={mode === "signup"} onClick={() => switchMode("signup")}>
                                Create account
                            </button>
                        </div>
                    )}

                    <form onSubmit={handleSubmit}>
                        <label className="field">
                            <span>Email</span>
                            <input
                                type="email"
                                required
                                autoComplete="email"
                                value={email}
                                onChange={(e) => setEmail(e.target.value)}
                            />
                        </label>

                        {mode !== "reset" && (
                            <label className="field">
                                <span>Password</span>
                                <input
                                    type="password"
                                    required
                                    minLength={mode === "signup" ? 8 : undefined}
                                    autoComplete={mode === "signup" ? "new-password" : "current-password"}
                                    value={password}
                                    onChange={(e) => setPassword(e.target.value)}
                                />
                                {mode === "signup" && <small className="hint">At least 8 characters.</small>}
                            </label>
                        )}

                        {mode === "signin" && (
                            <div className="form-row">
                                <button type="button" className="text-button" onClick={() => switchMode("reset")}>
                                    Forgot password?
                                </button>
                            </div>
                        )}

                        <button className="btn btn-block" type="submit" disabled={busy}>
                            {busy ? "Please wait" : SUBMIT_LABELS[mode]}
                        </button>
                    </form>

                    {mode === "reset" && (
                        <p className="form-foot">
                            <button type="button" className="text-button" onClick={() => switchMode("signin")}>
                                Back to sign in
                            </button>
                        </p>
                    )}

                    {message && <p className="notice notice-ok" role="status">{message}</p>}
                    {errorText && <p className="notice notice-error" role="alert">{errorText}</p>}
                </div>
            </main>
        </div>
    );
}