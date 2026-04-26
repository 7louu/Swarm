"use client";

import { useMemo } from "react";
import { cn } from "@/lib/utils";

interface PasswordStrengthProps {
  password: string;
  /** Minimum signup length enforced by the backend (default 8). */
  minLength?: number;
  className?: string;
}

export interface PasswordStrengthScore {
  /** 0 = empty, 1 = too short, 2 = weak, 3 = fair, 4 = strong, 5 = excellent. */
  score: 0 | 1 | 2 | 3 | 4 | 5;
  label: string;
}

/**
 * Lightweight password score — no zxcvbn dependency. Heuristics:
 *   - length >= minLength is the gate; below that, score = 1 ("Too short").
 *   - +1 per character class present (lowercase, uppercase, digit, symbol).
 *   - +1 if length >= minLength + 4 (i.e. >= 12 by default).
 *
 * The result is clamped into the 1..5 band so the visual bar always fills at
 * least one segment for any non-empty value, communicating progress.
 */
export function scorePassword(
  password: string,
  minLength = 8,
): PasswordStrengthScore {
  if (password.length === 0) return { score: 0, label: "" };
  if (password.length < minLength) {
    return { score: 1, label: "Too short" };
  }

  let raw = 0;
  if (/[a-z]/.test(password)) raw += 1;
  if (/[A-Z]/.test(password)) raw += 1;
  if (/[0-9]/.test(password)) raw += 1;
  if (/[^A-Za-z0-9]/.test(password)) raw += 1;
  if (password.length >= minLength + 4) raw += 1;

  const score = Math.max(2, Math.min(5, raw + 1)) as 2 | 3 | 4 | 5;
  const label =
    score === 2
      ? "Weak"
      : score === 3
        ? "Fair"
        : score === 4
          ? "Strong"
          : "Excellent";
  return { score, label };
}

const SEGMENT_COLORS: Record<1 | 2 | 3 | 4 | 5, string> = {
  1: "bg-destructive/70",
  2: "bg-destructive/60",
  3: "bg-amber-500/80",
  4: "bg-emerald-500/80",
  5: "bg-emerald-500",
};

export function PasswordStrength({
  password,
  minLength = 8,
  className,
}: PasswordStrengthProps) {
  const { score, label } = useMemo(
    () => scorePassword(password, minLength),
    [password, minLength],
  );

  // Hide the meter entirely when the field is empty so we don't draw the user's
  // attention to a control that isn't relevant yet.
  if (score === 0) return null;

  const colorClass = SEGMENT_COLORS[score];

  return (
    <div
      className={cn("flex flex-col gap-1.5", className)}
      aria-live="polite"
    >
      <div className="flex items-center gap-1" aria-hidden="true">
        {[1, 2, 3, 4, 5].map((segment) => (
          <span
            key={segment}
            className={cn(
              "h-1 flex-1 rounded-full transition-colors",
              segment <= score ? colorClass : "bg-muted",
            )}
          />
        ))}
      </div>
      <p className="text-xs text-muted-foreground">
        Password strength:{" "}
        <span className="font-medium text-foreground">{label}</span>
      </p>
    </div>
  );
}
