"use client";

import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const STEPS = [
  { path: "/welcome", label: "Welcome" },
  { path: "/profile", label: "Profile" },
  { path: "/use-case", label: "Use case" },
  { path: "/integrations", label: "Integrations" },
  { path: "/done", label: "Done" },
];

export function OnboardingStepper() {
  const pathname = usePathname();
  const currentIndex = STEPS.findIndex((s) => pathname?.startsWith(s.path));

  return (
    <ol className="flex items-center gap-2">
      {STEPS.map((step, index) => {
        const isActive = index === currentIndex;
        const isComplete = currentIndex >= 0 && index < currentIndex;
        return (
          <li key={step.path} className="flex items-center gap-2">
            <span
              className={cn(
                "flex h-6 w-6 items-center justify-center rounded-full text-xs font-medium",
                isActive && "bg-primary text-primary-foreground",
                isComplete && "bg-primary/20 text-primary",
                !isActive &&
                  !isComplete &&
                  "bg-muted text-muted-foreground"
              )}
              aria-current={isActive ? "step" : undefined}
            >
              {index + 1}
            </span>
            <span
              className={cn(
                "hidden text-xs sm:inline",
                isActive ? "text-foreground" : "text-muted-foreground"
              )}
            >
              {step.label}
            </span>
            {index < STEPS.length - 1 ? (
              <span
                aria-hidden="true"
                className="mx-1 h-px w-4 bg-border"
              />
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
