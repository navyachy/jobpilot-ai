import { API_BASE_URL } from "@/lib/config";
import { createClient } from "@/lib/supabase/client";

export class ApiError extends Error {
    status: number;

    constructor(status: number, message: string) {
        super(message);
        this.status = status;
    }
}

/** Call the FastAPI backend with the signed-in user's access token. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
    const { data } = await createClient().auth.getSession();
    const token = data.session?.access_token;
    if (!token) {
        throw new ApiError(401, "Not signed in");
    }
    const headers = new Headers(init.headers);
    headers.set("Authorization", `Bearer ${token}`);
    // JSON bodies are strings; file uploads (FormData) set their own Content-Type.
    if (typeof init.body === "string" && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
    }
    return fetch(`${API_BASE_URL}${path}`, { ...init, headers, cache: "no-store" });
}

type ValidationIssue = { loc?: unknown[]; msg?: string };

/** Call the backend and parse JSON. Throws ApiError with a readable message. */
export async function apiJson<T>(path: string, init: RequestInit = {}): Promise<T> {
    const response = await apiFetch(path, init);
    if (!response.ok) {
        let message = `Request failed (HTTP ${response.status})`;
        try {
            const body = await response.json();
            if (typeof body?.detail === "string") {
                message = body.detail;
            } else if (Array.isArray(body?.detail)) {
                message =
                    "Some fields need fixing: " +
                    (body.detail as ValidationIssue[])
                        .map((issue) => `${(issue.loc ?? []).slice(1).join(" → ")} ${issue.msg ?? ""}`.trim())
                        .join("; ");
            }
        } catch {
            // The response was not JSON; keep the generic message.
        }
        throw new ApiError(response.status, message);
    }
    if (response.status === 204) {
        return undefined as T;
    }
    return (await response.json()) as T;
}