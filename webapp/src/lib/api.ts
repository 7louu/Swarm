import type { ApiError } from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL;

export function apiUrl(path: string): string {
  return `${API_URL ?? ""}${path}`;
}

class ApiResponseError extends Error {
  status: number;
  data: ApiError;

  constructor(status: number, data: ApiError) {
    super(data.detail || `Request failed with status ${status}`);
    this.status = status;
    this.data = data;
  }
}

export { ApiResponseError };

 // Single-flight refresh: if multiple requests 401 in parallel, they all wait
 // on the same refresh promise so we only hit `/api/auth/refresh` once.

let inflightRefresh: Promise<boolean> | null = null;

async function refreshAccessToken(): Promise<boolean> {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    try {
      const resp = await fetch(`${API_URL}/api/auth/refresh`, {
        method: "POST",
        credentials: "include",
      });
      return resp.ok;
    } catch {
      return false;
    } finally {
      setTimeout(() => {
        inflightRefresh = null;
      }, 0);
    }
  })();
  return inflightRefresh;
}

function dispatchAuthExpired() {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event("auth:expired"));
}

const PUBLIC_PATH_PREFIXES = ["/login", "/signup", "/verify", "/auth/callback"];

function isOnPublicPath(): boolean {
  if (typeof window === "undefined") return false;
  return PUBLIC_PATH_PREFIXES.some((p) => window.location.pathname.startsWith(p));
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  _retried = false
): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };

  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!response.ok) {
    if (response.status === 401 && typeof window !== "undefined" && !_retried) {
      const isAuthEndpoint =
        path.startsWith("/api/auth/refresh") ||
        path.startsWith("/api/auth/login") ||
        path.startsWith("/api/auth/logout");

      if (!isAuthEndpoint) {
        const refreshed = await refreshAccessToken();
        if (refreshed) {
          return request<T>(path, options, true);
        }
        if (!isOnPublicPath()) {
          dispatchAuthExpired();
        }
      }
    }

    let errorData: ApiError;
    try {
      errorData = await response.json();
    } catch {
      errorData = { detail: `Request failed with status ${response.status}` };
    }

    throw new ApiResponseError(response.status, errorData);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

export const api = {
  get: <T>(path: string, init?: { signal?: AbortSignal }) =>
    request<T>(path, init),
  post: <T>(path: string, body?: unknown, init?: { signal?: AbortSignal }) =>
    request<T>(path, {
      method: "POST",
      body: body ? JSON.stringify(body) : undefined,
      signal: init?.signal,
    }),
  put: <T>(path: string, body?: unknown, init?: { signal?: AbortSignal }) =>
    request<T>(path, {
      method: "PUT",
      body: body ? JSON.stringify(body) : undefined,
      signal: init?.signal,
    }),
  delete: <T>(path: string, init?: { signal?: AbortSignal }) =>
    request<T>(path, { method: "DELETE", signal: init?.signal }),
  patch: <T>(path: string, body?: unknown, init?: { signal?: AbortSignal }) =>
    request<T>(path, {
      method: "PATCH",
      body: body ? JSON.stringify(body) : undefined,
      signal: init?.signal,
    }),
};
