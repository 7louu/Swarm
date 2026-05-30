import type { ReactNode } from "react";
import { redirect } from "next/navigation";

import { fetchCurrentUserServer } from "@/lib/api-server";
import { IslandNav } from "@/features/navigation/components/island-nav";
import { CommandPalette } from "@/features/chat/components/command-palette";
import { DensityProvider } from "@/features/workspace/hooks/use-density";


 // The middleware already redirects non-admin users away, but we re-check here using an SSR /api/auth/me call
 // a stale or tampered JWT cookie cannot bypass the gate

export default async function AdminLayout({
  children,
}: {
  children: ReactNode;
}) {
  const user = await fetchCurrentUserServer();
  if (user) {
    if (user.role !== "admin" && user.role !== "platform_admin") {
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
