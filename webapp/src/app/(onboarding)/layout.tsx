import type { ReactNode } from "react";
import { OnboardingStepper } from "@/features/onboarding/components/stepper";

export default function OnboardingLayout({
  children,
}: {
  children: ReactNode;
}) {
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
