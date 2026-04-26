"use client";

import { motion, useReducedMotion } from "framer-motion";
import Link from "next/link";
import { Loader2, MailCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api, ApiResponseError } from "@/lib/api";
import { AuthCard } from "./auth-card";
import { AuthError } from "./auth-error";

const COOLDOWN_SECONDS = 30;

interface CheckEmailCardProps {
  email: string;
}

/**
 * Post-signup success state. Confirms the verification email was sent and
 * offers a rate-limited resend button (30s cooldown client-side; the backend
 * also rate limits, so this is purely UX padding).
 */
export function CheckEmailCard({ email }: CheckEmailCardProps) {
  const reducedMotion = useReducedMotion();
  const [cooldown, setCooldown] = useState(0);
  const [isResending, setIsResending] = useState(false);
  const [resentAt, setResentAt] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const id = window.setInterval(() => {
      setCooldown((c) => Math.max(0, c - 1));
    }, 1000);
    return () => window.clearInterval(id);
  }, [cooldown]);

  async function handleResend() {
    setError(null);
    setIsResending(true);
    try {
      // Backend always responds 202 to avoid email enumeration, so a non-error
      // result here just means "we tried".
      await api.post("/api/auth/resend-verification", { email });
      setResentAt(Date.now());
      setCooldown(COOLDOWN_SECONDS);
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setError(err.data.detail);
      } else {
        setError("Could not resend the email. Please try again.");
      }
    } finally {
      setIsResending(false);
    }
  }

  return (
    <AuthCard
      title="Check your email"
      description={
        <>
          We sent a verification link to{" "}
          <span className="font-medium text-foreground">{email}</span>. Click
          the link to activate your account and continue onboarding.
        </>
      }
      footer={
        <>
          Already verified?{" "}
          <Link
            href="/login?from=/welcome"
            className="font-medium text-foreground underline-offset-4 hover:underline"
          >
            Sign in
          </Link>
        </>
      }
    >
      <div className="flex flex-col items-center gap-5 py-2">
        <motion.span
          aria-hidden="true"
          className="inline-flex h-16 w-16 items-center justify-center rounded-full bg-primary/10 text-primary"
          animate={
            reducedMotion ? { scale: 1 } : { scale: [0.95, 1.05, 0.95] }
          }
          transition={
            reducedMotion
              ? { duration: 0 }
              : { duration: 2.4, repeat: Infinity, ease: "easeInOut" }
          }
        >
          <MailCheck className="h-7 w-7" aria-hidden="true" />
        </motion.span>

        <p className="text-center text-sm text-muted-foreground">
          The link expires in 24 hours. Check your spam folder if you don&apos;t
          see it.
        </p>

        <AuthError message={error} className="w-full" />

        {resentAt ? (
          <p
            role="status"
            className="text-center text-xs text-emerald-600 dark:text-emerald-400"
          >
            Sent! Check your inbox in a moment.
          </p>
        ) : null}

        <Button
          type="button"
          variant="outline"
          onClick={handleResend}
          disabled={isResending || cooldown > 0}
          className="w-full"
        >
          {isResending ? (
            <>
              <Loader2
                className="mr-2 h-4 w-4 animate-spin"
                aria-hidden="true"
              />
              Sending...
            </>
          ) : cooldown > 0 ? (
            `Resend in ${cooldown}s`
          ) : (
            "Resend verification email"
          )}
        </Button>
      </div>
    </AuthCard>
  );
}
