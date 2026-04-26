"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { useAuthProviders } from "@/hooks/use-auth-providers";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiResponseError } from "@/lib/api";
import { GoogleButton } from "@/components/google-button";
import { AuthShell } from "@/features/auth/components/auth-shell";
import { AuthCard } from "@/features/auth/components/auth-card";
import { AuthError } from "@/features/auth/components/auth-error";
import { AgentSpotlight } from "@/features/auth/components/agent-spotlight";
import { AgentRibbon } from "@/features/auth/components/agent-ribbon";
import { PasswordField } from "@/features/auth/components/password-field";

function LoginForm() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const emailRef = useRef<HTMLInputElement>(null);
  const { login } = useAuth();
  const providers = useAuthProviders();
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    emailRef.current?.focus();
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      await login(email, password);
      const from = searchParams.get("from") ?? "/home";
      router.push(from);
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

  return (
    <>
      <AgentRibbon className="lg:hidden" />
      <AuthCard
        title="Welcome back"
        description="Sign in to your AI team."
        footer={
          <>
            Don&apos;t have an account?{" "}
            <Link
              href="/signup"
              className="font-medium text-foreground underline-offset-4 hover:underline"
            >
              Sign up
            </Link>
          </>
        }
      >
        {providers?.google_enabled ? (
          <>
            <GoogleButton disabled={isSubmitting} />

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
            <Label htmlFor="email">Email</Label>
            <Input
              ref={emailRef}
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
              autoComplete="current-password"
              disabled={isSubmitting}
            />
          </div>

          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? (
              <>
                <Loader2
                  className="mr-2 h-4 w-4 animate-spin"
                  aria-hidden="true"
                />
                Signing in...
              </>
            ) : (
              "Sign in"
            )}
          </Button>
        </form>
      </AuthCard>
    </>
  );
}

export default function LoginPage() {
  return (
    <AuthShell aside={<AgentSpotlight />}>
      <Suspense>
        <LoginForm />
      </Suspense>
    </AuthShell>
  );
}
