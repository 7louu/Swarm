import type { ReactNode } from "react";
import { redirect } from "next/navigation";

import { fetchCurrentUserServer } from "@/lib/api-server";
import { IslandNav } from "@/features/navigation/components/island-nav";
import { CommandPalette } from "@/features/chat/components/command-palette";
import { DensityProvider } from "@/features/workspace/hooks/use-density";

/**
 * Authenticated shell for /(admin) routes.
 *
 * Defense in depth: the middleware (proxy.ts) already redirects non-admin
 * users away, but we re-check here using an SSR /api/auth/me call so a
 * stale or tampered JWT cookie cannot bypass the gate — the backend is
 * always consulted before rendering admin content.
 *
 * As with (app)/layout.tsx, if the /me call fails transiently (user is
 * null) we trust the proxy's earlier decision and let the page render
 * its own error state rather than bounce-looping to /login.
 */
export default async function AdminLayout({
  children,
}: {
  children: ReactNode;
}) {
  const user = await fetchCurrentUserServer();
  if (user) {
    if (user.role !== "admin" && user.role !== "super_admin") {
      redirect("/home");
    }
    if (!user.onboarding_completed) {
      redirect("/welcome");
    }
  }
  return (
    <DensityProvider>
      <div className="flex min-h-full flex-1 flex-col pt-20 md:pt-24">
        <IslandNav />
        {children}
        <CommandPalette />
      </div>
    </DensityProvider>
  );
}
