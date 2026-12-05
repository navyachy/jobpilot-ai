import type { EmailOtpType } from "@supabase/supabase-js";
import { NextResponse, type NextRequest } from "next/server";

import { createClient } from "@/lib/supabase/server";

/** Only allow redirects to paths on this site (prevents open redirects). */
function safeNextPath(value: string | null): string {
    if (value && value.startsWith("/") && !value.startsWith("//") && !value.startsWith("/\\")) {
        return value;
    }
    return "/dashboard";
}

export async function GET(request: NextRequest) {
    const { searchParams, origin } = request.nextUrl;
    const code = searchParams.get("code");
    const tokenHash = searchParams.get("token_hash");
    const type = searchParams.get("type") as EmailOtpType | null;
    const next = safeNextPath(searchParams.get("next"));

    const supabase = await createClient();
    let failed = true;

    if (code) {
        const { error } = await supabase.auth.exchangeCodeForSession(code);
        failed = Boolean(error);
    } else if (tokenHash && type) {
        const { error } = await supabase.auth.verifyOtp({ type, token_hash: tokenHash });
        failed = Boolean(error);
    }

    if (failed) {
        return NextResponse.redirect(new URL("/login?error=link", origin));
    }
    return NextResponse.redirect(new URL(next, origin));
}