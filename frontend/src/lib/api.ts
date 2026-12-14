export const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1").replace(/\/$/, "");

export type User = { id: string; email: string; full_name: string; is_active: boolean; created_at: string };
export type KnowledgeBase = { id: string; name: string; description: string | null; created_at: string; updated_at: string };
export type Document = { id: string; knowledge_base_id: string; original_filename: string; content_type: string; extension: string; size_bytes: number; status: string; error_message: string | null; created_at: string };
export type Conversation = { id: string; knowledge_base_id: string; title: string; created_at: string; updated_at: string };
export type Message = { id: string; role: string; content: string; sources: { document_name?: string; excerpt?: string; page_number?: number | null }[] | null; created_at: string };

type TokenPair = { access_token: string; refresh_token: string; token_type: string };
const ACCESS = "knowbase.access";
const REFRESH = "knowbase.refresh";
let refreshPromise: Promise<boolean> | null = null;

export const tokenStore = {
  getAccess: () => typeof window === "undefined" ? null : sessionStorage.getItem(ACCESS),
  set: (tokens: TokenPair) => {
    sessionStorage.setItem(ACCESS, tokens.access_token);
    sessionStorage.setItem(REFRESH, tokens.refresh_token);
  },
  clear: () => {
    if (typeof window !== "undefined") {
      sessionStorage.removeItem(ACCESS);
      sessionStorage.removeItem(REFRESH);
    }
  },
  hasSession: () => typeof window !== "undefined" && !!sessionStorage.getItem(ACCESS),
};

async function refreshAccess(): Promise<boolean> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      const refresh_token = sessionStorage.getItem(REFRESH);
      if (!refresh_token) return false;
      try {
        const response = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token }),
        });
        if (!response.ok) return false;
        tokenStore.set(await response.json() as TokenPair);
        return true;
      } catch {
        return false;
      }
    })();
  }
  try {
    return await refreshPromise;
  } finally {
    refreshPromise = null;
  }
}

export async function api<T>(path: string, options: RequestInit = {}, authenticated = true): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (authenticated) {
    const access = tokenStore.getAccess();
    if (access) headers.set("Authorization", `Bearer ${access}`);
  }
  let response = await fetch(`${API_BASE}${path}`, { ...options, headers, cache: "no-store" });
  if (response.status === 401 && authenticated && await refreshAccess()) {
    headers.set("Authorization", `Bearer ${tokenStore.getAccess()}`);
    response = await fetch(`${API_BASE}${path}`, { ...options, headers, cache: "no-store" });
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
  const refresh_token = sessionStorage.getItem(REFRESH);
  if (refresh_token) {
    try {
      await api<void>("/auth/logout", { method: "POST", body: JSON.stringify({ refresh_token }) });
    } catch {
      // Local session cleanup must succeed even if the API is unavailable.
    } finally {
      tokenStore.clear();
    }
  } else tokenStore.clear();
}
