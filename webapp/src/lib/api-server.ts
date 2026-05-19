import { cookies } from "next/headers";

import type { ApiError, User } from "@/types";


// Server-side API helper for Server Components / layouts.
// Forwards the incoming request's cookies to the backend so httpOnly auth cookies flow through during SSR.
const SERVER_API_URL =
  process.env.INTERNAL_API_URL ?? process.env.NEXT_PUBLIC_API_URL;

class ApiResponseError extends Error {
  status: number;
  data: ApiError;

  constructor(status: number, data: ApiError) {
    super(data.detail || `Request failed with status ${status}`);
    this.status = status;
    this.data = data;
  }
}

async function serverRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const cookieStore = await cookies();
  const cookieHeader = cookieStore
    .getAll()
    .map((c) => `${c.name}=${c.value}`)
    .join("; ");

  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string>),
  };
  if (cookieHeader) {
    headers["Cookie"] = cookieHeader;
  }

  const response = await fetch(`${SERVER_API_URL}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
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

// Fetch the currently logged-in user via cookie-based SSR call.
export async function fetchCurrentUserServer(): Promise<User | null> {
  try {
    return await serverRequest<User>("/api/auth/me");
  } catch {
    return null;
  }
}
