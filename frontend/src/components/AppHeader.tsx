"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { createClient } from "@/lib/supabase/client";

const LINKS = [
    { href: "/dashboard", label: "Dashboard" },
    { href: "/profile", label: "Profile" },
    { href: "/preferences", label: "Preferences" },
];

export default function AppHeader({ email }: { email: string }) {
    const pathname = usePathname();
    const router = useRouter();

    async function signOut() {
        await createClient().auth.signOut();
        router.push("/login");
        router.refresh();
    }

    return (
        <header className="topbar">
            <div className="brand-nav">
                <Link href="/dashboard" className="wordmark">
                    <span className="wordmark-mark" aria-hidden="true" />
                    JobPilot
                </Link>
                <nav className="nav-links" aria-label="Main">
                    {LINKS.map((link) => (
                        <Link
                            key={link.href}
                            href={link.href}
                            aria-current={pathname === link.href ? "page" : undefined}
                        >
                            {link.label}
                        </Link>
                    ))}
                </nav>
            </div>
            <div className="user-chip">
                <span>{email}</span>
                <button className="btn btn-quiet" type="button" onClick={signOut}>
                    Sign out
                </button>
            </div>
        </header>
    );
}