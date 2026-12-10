import { API_BASE_URL } from "@/lib/config";
import { createClient } from "@/lib/supabase/client";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// ---- Slow-request notice (the free backend sleeps when idle) ----
type SlowListener = (slow: boolean) => void;
const slowListeners = new Set<SlowListener>();
let slowCount = 0;
const SLOW_AFTER_MS = 4000;

export function onSlowRequests(listener: SlowListener): () => void {
  slowListeners.add(listener);
  return () => {
    slowListeners.delete(listener);
  };
}

function changeSlowCount(delta: number) {
  const wasSlow = slowCount > 0;
  slowCount += delta;
  const isSlow = slowCount > 0;
  if (wasSlow !== isSlow) slowListeners.forEach((listener) => listener(isSlow));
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

  // Page loads should be quick; AI work is expected to be slow, so it isn't watched.
  const method = (init.method ?? "GET").toUpperCase();
  const watch = method === "GET" || path === "/api/me/initialize";
  let flagged = false;
  const timer = watch
    ? setTimeout(() => {
        flagged = true;
        changeSlowCount(1);
      }, SLOW_AFTER_MS)
    : null;
  try {
    return await fetch(`${API_BASE_URL}${path}`, { ...init, headers, cache: "no-store" });
  } finally {
    if (timer) clearTimeout(timer);
    if (flagged) changeSlowCount(-1);
  }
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
            .map((issue) => `${(issue.loc ?? []).slice(1).join(" -> ")} ${issue.msg ?? ""}`.trim())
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
// ---- Account initialisation, once per signed-in user per visit ----
const initialisations = new Map<string, Promise<unknown>>();

export async function ensureInitialized(): Promise<unknown> {
  const { data } = await createClient().auth.getSession();
  const userId = data.session?.user.id ?? "anonymous";
  let pending = initialisations.get(userId);
  if (!pending) {
    pending = apiJson<unknown>("/api/me/initialize", { method: "POST" }).catch((err) => {
      initialisations.delete(userId);
      throw err;
    });
    initialisations.set(userId, pending);
  }
  return pending;
}