"use client";

import { buttonVariants } from "@/components/ui/button";
import { useAuthProviders } from "@/hooks/use-auth-providers";
import { cn } from "@/lib/utils";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface GoogleButtonProps {
  label?: string;
  disabled?: boolean;
}

export function GoogleButton({
  label = "Continue with Google",
  disabled,
}: GoogleButtonProps) {
  const providers = useAuthProviders();

  if (providers === null) {
    return (
      <div
        aria-hidden="true"
        className={cn(
          buttonVariants({ variant: "outline" }),
          "w-full animate-pulse opacity-40"
        )}
      >
        &nbsp;
      </div>
    );
  }

  if (!providers.google_enabled) {
    return null;
  }

  return (
    <a
      href={disabled ? undefined : `${API_URL}/api/auth/google/login`}
      aria-disabled={disabled}
      className={cn(
        buttonVariants({ variant: "outline" }),
        "w-full",
        disabled && "pointer-events-none opacity-50"
      )}
    >
      <GoogleIcon className="mr-2 h-4 w-4" aria-hidden="true" />
      {label}
    </a>
  );
}

function GoogleIcon({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        fill="#EA4335"
        d="M12 10.8v3.6h5.04c-.22 1.16-.9 2.14-1.92 2.8l3.1 2.4c1.82-1.68 2.88-4.16 2.88-7.08 0-.66-.06-1.3-.18-1.92H12z"
      />
      <path
        fill="#34A853"
        d="M6.7 14.24 6 14.78l-2.4 1.86C5.14 19.56 8.32 21.6 12 21.6c2.7 0 4.96-.9 6.6-2.44l-3.1-2.4c-.86.58-1.96.92-3.5.92-2.68 0-4.96-1.8-5.78-4.24z"
      />
      <path
        fill="#4A90E2"
        d="M3.6 7.36A9.6 9.6 0 0 0 2.4 12c0 1.68.4 3.26 1.2 4.64l3.1-2.4a5.8 5.8 0 0 1 0-4.48l-3.1-2.4z"
      />
      <path
        fill="#FBBC05"
        d="M12 6.84c1.48 0 2.8.52 3.86 1.5l2.74-2.74C16.96 3.94 14.7 3 12 3 8.32 3 5.14 5.04 3.6 7.36l3.1 2.4C7.52 7.32 9.8 6.84 12 6.84z"
      />
    </svg>
  );
}
