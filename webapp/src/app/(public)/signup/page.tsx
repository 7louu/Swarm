"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { GoogleButton } from "@/components/google-button";
import { useAuthProviders } from "@/hooks/use-auth-providers";
import type { User } from "@/types";
import { AuthShell } from "@/features/auth/components/auth-shell";
import { AuthCard } from "@/features/auth/components/auth-card";
import { AuthError } from "@/features/auth/components/auth-error";
import { AgentSpotlight } from "@/features/auth/components/agent-spotlight";
import { AgentRibbon } from "@/features/auth/components/agent-ribbon";
import { PasswordField } from "@/features/auth/components/password-field";
import {
  PasswordStrength,
  scorePassword,
} from "@/features/auth/components/password-strength";
import { CheckEmailCard } from "@/features/auth/components/check-email-card";

export default function SignupPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submittedEmail, setSubmittedEmail] = useState<string | null>(null);
  const providers = useAuthProviders();
  const nameRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    nameRef.current?.focus();
  }, []);

  // Disable submit while the password is too weak. The backend enforces
  // length but a soft client gate avoids round-tripping rejected requests.
  const passwordScore = useMemo(() => scorePassword(password).score, [password]);
  const passwordTooWeak = password.length > 0 && passwordScore < 2;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      await api.post<User>("/api/auth/signup", {
        email,
        password,
        display_name: displayName || undefined,
      });
      setSubmittedEmail(email);
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setError(err.data.detail);
      } else {
        setError("An unexpected error occurred. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  if (submittedEmail) {
    return (
      <AuthShell aside={<AgentSpotlight />}>
        <AgentRibbon className="lg:hidden" />
        <CheckEmailCard email={submittedEmail} />
      </AuthShell>
    );
  }

  return (
    <AuthShell aside={<AgentSpotlight />}>
      <AgentRibbon className="lg:hidden" />
      <AuthCard
        title="Create your account"
        description="Build your AI team in a minute."
        footer={
          <>
            Already have an account?{" "}
            <Link
              href="/login"
              className="font-medium text-foreground underline-offset-4 hover:underline"
            >
              Sign in
            </Link>
          </>
        }
      >
        {providers?.google_enabled ? (
          <>
            <GoogleButton label="Sign up with Google" disabled={isSubmitting} />

            <div className="relative">
              <div className="absolute inset-0 flex items-center">
                <span className="w-full border-t border-border" />
              </div>
              <div className="relative flex justify-center text-xs uppercase">
                <span className="bg-card px-2 text-muted-foreground">
                  or with email
                </span>
              </div>
            </div>
          </>
        ) : null}

        <form onSubmit={handleSubmit} className="space-y-4">
          <AuthError message={error} />

          <div className="space-y-1.5">
            <Label htmlFor="display_name">Name</Label>
            <Input
              ref={nameRef}
              id="display_name"
              type="text"
              placeholder="Your name"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              autoComplete="name"
              disabled={isSubmitting}
              maxLength={120}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="email">Email</Label>
            <Input
              id="email"
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
              disabled={isSubmitting}
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="password">Password</Label>
            <PasswordField
              id="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              autoComplete="new-password"
              disabled={isSubmitting}
              minLength={8}
              maxLength={128}
            />
            <PasswordStrength password={password} />
          </div>

          <Button
            type="submit"
            className="w-full"
            disabled={isSubmitting || passwordTooWeak}
          >
            {isSubmitting ? (
              <>
                <Loader2
                  className="mr-2 h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
                Creating account...
              </>
            ) : (
              "Create account"
            )}
          </Button>
        </form>
      </AuthCard>
    </AuthShell>
  );
}
