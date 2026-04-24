import type { ReactNode } from "react";
import { redirect } from "next/navigation";
import { fetchCurrentUserServer } from "@/lib/api-server";
import { OnboardingStepper } from "@/features/onboarding/components/stepper";

export default async function OnboardingLayout({
  children,
}: {
  children: ReactNode;
}) {
  const user = await fetchCurrentUserServer();
  // Same reasoning as (app)/layout.tsx: never redirect to /login from a
  // layout — it creates a proxy bounce-loop when the SSR /me fetch fails.
  // Already completed onboarding — skip the flow entirely.
  if (user?.onboarding_completed) {
    redirect("/home");
  }
  return (
    <div className="flex min-h-screen flex-col bg-background">
      <header className="border-b border-border">
        <div className="mx-auto flex w-full max-w-3xl items-center justify-between px-6 py-4">
          <span className="font-heading text-lg font-semibold tracking-tight">
            Swarm
          </span>
          <OnboardingStepper />
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center p-6">
        <div className="w-full max-w-xl">{children}</div>
      </main>
    </div>
  );
}
