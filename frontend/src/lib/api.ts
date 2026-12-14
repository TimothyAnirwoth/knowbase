export const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");

export type User = { id: string; email: string; full_name: string; is_active: boolean; created_at: string };
export type KnowledgeBase = { id: string; name: string; description: string | null; created_at: string; updated_at: string };
export type Document = { id: string; knowledge_base_id: string; original_filename: string; content_type: string; extension: string; size_bytes: number; status: string; error_message: string | null; created_at: string };
export type Conversation = { id: string; knowledge_base_id: string; title: string; created_at: string; updated_at: string };
export type Message = { id: string; role: string; content: string; sources: { document_name?: string; excerpt?: string; page_number?: number | null }[] | null; created_at: string };

let csrfToken: string | null = null;
let refreshPromise: Promise<boolean> | null = null;

export const tokenStore = {
  clear: () => { csrfToken = null; },
  hasSession: () => typeof window !== "undefined",
};

async function ensureCsrf(): Promise<string> {
  if (csrfToken) return csrfToken;
  const response = await fetch(`${API_BASE}/auth/csrf`, { credentials: "include", cache: "no-store" });
  if (!response.ok) throw new Error("Unable to initialize secure session");
  const payload = await response.json() as { csrf_token: string };
  csrfToken = payload.csrf_token;
  return csrfToken;
}

async function refreshAccess(): Promise<boolean> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const token = await ensureCsrf();
        const response = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          credentials: "include",
          headers: { "X-CSRF-Token": token },
        });
        return response.ok;
      } catch {
        return false;
      }
    })();
  }
  try { return await refreshPromise; }
  finally { refreshPromise = null; }
}

export async function api<T>(path: string, options: RequestInit = {}, authenticated = true): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const method = (options.method || "GET").toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers.set("X-CSRF-Token", await ensureCsrf());
  }
  const request = () => fetch(`${API_BASE}${path}`, {
    ...options, method, headers, credentials: "include", cache: "no-store",
  });
  let response = await request();
  if (response.status === 401 && authenticated && path !== "/auth/refresh" && await refreshAccess()) {
    response = await request();
  }
  if (response.status === 204) return undefined as T;
  const payload = await response.json().catch(() => null) as { detail?: string } | null;
  if (!response.ok) {
    if (response.status === 401 && authenticated) tokenStore.clear();
    throw new Error(payload?.detail || `Request failed (${response.status})`);
  }
  return payload as T;
}

export async function signOut() {
  try {
    await api<void>("/auth/logout", { method: "POST" });
  } catch {
    tokenStore.clear();
  }
}
