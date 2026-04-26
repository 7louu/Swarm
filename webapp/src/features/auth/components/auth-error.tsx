import { AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

interface AuthErrorProps {
  message: string | null | undefined;
  className?: string;
}

/**
 * Pre-styled inline error block used by every auth surface so failure states
 * look identical across login, signup, and verify. Renders nothing when there
 * is no message — callers can mount it unconditionally.
 */
export function AuthError({ message, className }: AuthErrorProps) {
  if (!message) return null;
  return (
    <div
      role="alert"
      className={cn(
        "flex items-start gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2.5 text-sm text-destructive",
        className,
      )}
    >
      <AlertCircle
        className="mt-0.5 h-4 w-4 shrink-0"
        aria-hidden="true"
      />
      <span className="min-w-0 leading-snug">{message}</span>
    </div>
  );
}
