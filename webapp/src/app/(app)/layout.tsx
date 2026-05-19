import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { IslandNav } from "@/features/navigation/components/island-nav";
import { CommandPalette } from "@/features/chat/components/command-palette";

// The proxy already guarantees that only requests with a
// valid session cookie reach this layout, so we don't redirect to /login
export default async function AppLayout({ children }: { children: ReactNode }) {
  const user = await fetchCurrentUserServer();
  if (user && !user.onboarding_completed) {
    redirect("/welcome");
  }
  return (
    <div className="flex min-h-full flex-1 flex-col">
      <IslandNav />
      {children}
      {/* Mounted once so command palette is available on every authenticated page. */}
      <CommandPalette />
    </div>
  );
}