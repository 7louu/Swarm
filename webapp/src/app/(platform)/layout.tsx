import type { ReactNode } from "react";
import { redirect } from "next/navigation";

import { fetchCurrentUserServer } from "@/lib/api-server";
import { IslandNav } from "@/features/navigation/components/island-nav";
import { CommandPalette } from "@/features/chat/components/command-palette";
import { DensityProvider } from "@/features/workspace/hooks/use-density";

export default async function PlatformLayout({
  children,
}: {
  children: ReactNode;
}) {
  const user = await fetchCurrentUserServer();
  if (user) {
    if (user.role !== "platform_admin") {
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
