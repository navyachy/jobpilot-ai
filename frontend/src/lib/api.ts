import { API_BASE_URL } from "@/lib/config";
import { createClient } from "@/lib/supabase/client";

/** Call the FastAPI backend with the signed-in user's access token. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
    const { data } = await createClient().auth.getSession();
    const token = data.session?.access_token;
    if (!token) {
        throw new Error("Not signed in");
    }
    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${token}`);
    if (init.body && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
    }
    return fetch(`${API_BASE_URL}${path}`, { ...init, headers, cache: "no-store" });
}