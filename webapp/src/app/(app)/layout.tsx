import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { IslandNav } from "@/features/navigation/components/island-nav";
import { CommandPalette } from "@/features/chat/components/command-palette";

// Authenticated shell. The proxy already guarantees that only requests with a
// valid session cookie reach this layout, so we must NOT redirect to /login
// here — doing so when the SSR /me fetch fails transiently would create an
// inescapable proxy bounce-loop (/home → /login → proxy → /home → ...).
// The only gate we enforce here is the onboarding gate.
export default async function AppLayout({ children }: { children: ReactNode }) {
  const user = await fetchCurrentUserServer();
  // Onboarding gate: send incomplete users to /welcome.
  // If user is null (transient backend error), trust the proxy and let the
  // page render — it will surface its own error state rather than loop.
  if (user && !user.onboarding_completed) {
    redirect("/welcome");
  }
  return (
    <div className="flex min-h-full flex-1 flex-col">
      <IslandNav />
      {children}
      {/* Mounted once so Ctrl+K / Cmd+K is available on every authenticated page. */}
      <CommandPalette />
    </div>
  );
}