"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AlertOctagon, CheckCircle2, Loader2 } from "lucide-react";
import { api, ApiResponseError } from "@/lib/api";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { AuthShell } from "@/features/auth/components/auth-shell";
import { AuthCard } from "@/features/auth/components/auth-card";
import { AgentSpotlight } from "@/features/auth/components/agent-spotlight";
import { AgentRibbon } from "@/features/auth/components/agent-ribbon";

interface VerifyResponse {
  status: string;
  already_verified: boolean;
  email: string;
}

type VerifyState =
  | { kind: "loading" }
  | { kind: "success"; payload: VerifyResponse }
  | { kind: "error"; message: string };

export default function VerifyPage() {
  const params = useParams<{ token: string }>();
  const token = params?.token;
  // Initialize directly from props so we don't kick off a setState inside the
  // effect when the token is missing — the dynamic segment guarantees a value
  // in practice, but this is the type-safe path.
  const [state, setState] = useState<VerifyState>(() =>
    token ? { kind: "loading" } : { kind: "error", message: "Missing verification token." },
  );

  useEffect(() => {
    if (!token) return;
    const controller = new AbortController();
    (async () => {
      try {
        const payload = await api.get<VerifyResponse>(
          `/api/auth/verify/${encodeURIComponent(token)}`,
          { signal: controller.signal },
        );
        setState({ kind: "success", payload });
      } catch (err) {
        // AbortError fires when the user navigates away mid-request — silent.
        if (err instanceof DOMException && err.name === "AbortError") return;
        if (err instanceof ApiResponseError) {
          setState({ kind: "error", message: err.data.detail });
        } else {
          setState({
            kind: "error",
            message: "Something went wrong verifying your email.",
          });
        }
      }
    })();
    return () => controller.abort();
  }, [token]);

  return (
    <AuthShell aside={<AgentSpotlight />}>
      <AgentRibbon className="lg:hidden" />
      <div aria-live="polite">
        {state.kind === "loading" ? (
          <AuthCard
            title="Verifying your email"
            description="Hang tight, this only takes a second."
          >
            <div className="flex items-center justify-center py-6">
              <Loader2
                className="h-8 w-8 animate-spin text-muted-foreground"
                aria-hidden="true"
              />
            </div>
          </AuthCard>
        ) : state.kind === "success" ? (
          <AuthCard
            title={
              state.payload.already_verified
                ? "Already verified"
                : "Email verified"
            }
            description={
              <>
                You&apos;re verified,{" "}
                <span className="font-medium text-foreground">
                  {state.payload.email}
                </span>
                . Sign in to finish setting up your workspace.
              </>
            }
          >
            <div className="flex flex-col items-center gap-5 py-2">
              <span
                aria-hidden="true"
                className="inline-flex h-16 w-16 items-center justify-center rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
              >
                <CheckCircle2 className="h-8 w-8" />
              </span>
              <Link
                href="/login?from=/welcome"
                className={cn(buttonVariants(), "w-full")}
              >
                Sign in to continue
              </Link>
            </div>
          </AuthCard>
        ) : (
          <AuthCard
            title="We couldn't verify this link"
            description={state.message}
          >
            <div className="flex flex-col items-center gap-5 py-2">
              <span
                aria-hidden="true"
                className="inline-flex h-16 w-16 items-center justify-center rounded-full bg-destructive/10 text-destructive"
              >
                <AlertOctagon className="h-8 w-8" />
              </span>
              <p className="text-center text-sm text-muted-foreground">
                Verification links expire after 24 hours. You can request a new
                one by signing up again, or sign in if your account is already
                verified.
              </p>
              <div className="flex w-full flex-col gap-2 sm:flex-row">
                <Link
                  href="/login"
                  className={cn(buttonVariants({ variant: "outline" }), "flex-1")}
                >
                  Back to sign in
                </Link>
                <Link
                  href="/signup"
                  className={cn(buttonVariants(), "flex-1")}
                >
                  Sign up again
                </Link>
              </div>
            </div>
          </AuthCard>
        )}
      </div>
    </AuthShell>
  );
}
