import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";

// Authenticated shell. Proxy guarantees the request carries a session cookie
// before reaching this layout. Here we additionally enforce that the user has
// completed onboarding — anyone who hasn't is sent to /welcome to finish it.
export default async function AppLayout({ children }: { children: ReactNode }) {
  const user = await fetchCurrentUserServer();
  if (!user) {
    redirect("/login");
  }
  if (!user.onboarding_completed) {
    redirect("/welcome");
  }
  return <div className="flex min-h-full flex-1 flex-col">{children}</div>;
}