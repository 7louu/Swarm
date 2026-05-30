import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import { decodeSessionClaims } from "@/lib/jwt-edge";

const PUBLIC_PATHS = [
  "/login",
  "/signup",
  "/verify",
  "/auth/callback",
];

const SESSION_COOKIE = "swarm_session";
const REFRESH_COOKIE = "swarm_refresh";

function isPublic(pathname: string) {
  return PUBLIC_PATHS.some(
    (p) => pathname === p || pathname.startsWith(`${p}/`)
  );
}

// Routes that live in the (admin) route group (admin + platform_admin only).
const ADMIN_PREFIXES = ["/admin", "/users"];
// Routes that live in the (platform) route group (platform_admin only).
const PLATFORM_PREFIXES = ["/roles", "/flags", "/docs"];

function matchesPrefix(pathname: string, prefixes: string[]) {
  return prefixes.some(
    (p) => pathname === p || pathname.startsWith(`${p}/`)
  );
}

function isAdminPath(pathname: string) {
  return matchesPrefix(pathname, ADMIN_PREFIXES);
}

function isPlatformPath(pathname: string) {
  return matchesPrefix(pathname, PLATFORM_PREFIXES);
}

export default function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const sessionToken = request.cookies.get(SESSION_COOKIE)?.value;
  const refreshToken = request.cookies.get(REFRESH_COOKIE)?.value;
  const hasSession = !!sessionToken;
  // Treat presence of either cookie as "authenticated enough to render".
  // The client will silently refresh the access cookie on the first 401.
  const hasAnyAuth = hasSession || !!refreshToken;

  // Unauthenticated access to any protected path -> /login?from=<path>
  if (!hasAnyAuth && !isPublic(pathname)) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("from", pathname);
    return NextResponse.redirect(loginUrl);
  }

  // Authenticated user hitting a public auth page -> /home
  if (hasAnyAuth && isPublic(pathname)) {
    return NextResponse.redirect(new URL("/home", request.url));
  }

  // Role gates for (admin) and (platform) groups. We can only decode the access
  // JWT; if it's missing (refresh-only state) we fall through and let the
  // server-rendered page enforce after the silent refresh on the client.
  if (hasSession && (isAdminPath(pathname) || isPlatformPath(pathname))) {
    const claims = sessionToken ? decodeSessionClaims(sessionToken) : null;
    const role = claims?.role;

    if (isPlatformPath(pathname) && role !== "platform_admin") {
      return NextResponse.redirect(new URL("/home", request.url));
    }
    if (
      isAdminPath(pathname) &&
      role !== "admin" &&
      role !== "platform_admin"
    ) {
      return NextResponse.redirect(new URL("/home", request.url));
    }
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    // Skip Next internals, static assets, and API routes (handled by backend)
    "/((?!_next/static|_next/image|favicon.ico|api).*)",
  ],
};
