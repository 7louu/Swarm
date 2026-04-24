"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { User } from "@/types";

interface SecurityFormProps {
  initialUser: User | null;
}

export function SecurityForm({ initialUser }: SecurityFormProps) {
  const { user, refresh } = useAuth();

  // SSR-fail recovery so account status renders correctly.
  useEffect(() => {
    if (!user) void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Prefer live client user; fall back to SSR payload.
  const effectiveUser = user ?? initialUser;
  const isLocal = effectiveUser?.auth_provider === "local";

  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [pwdError, setPwdError] = useState<string | null>(null);
  const [pwdSuccess, setPwdSuccess] = useState<string | null>(null);
  const [pwdSubmitting, setPwdSubmitting] = useState(false);

  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [resendError, setResendError] = useState<string | null>(null);
  const [resendSubmitting, setResendSubmitting] = useState(false);

  async function handlePasswordSubmit(e: React.FormEvent) {
    e.preventDefault();
    setPwdError(null);
    setPwdSuccess(null);
    if (password.length < 8) {
      setPwdError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setPwdError("Passwords do not match.");
      return;
    }
    setPwdSubmitting(true);
    try {
      await api.patch<User>("/api/auth/me", { password });
      setPassword("");
      setConfirm("");
      setPwdSuccess("Password updated.");
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setPwdError(err.data.detail);
      } else {
        setPwdError("Could not update your password. Please try again.");
      }
    } finally {
      setPwdSubmitting(false);
    }
  }

  async function handleResend() {
    setResendError(null);
    setResendMessage(null);
    setResendSubmitting(true);
    try {
      if (!effectiveUser) return;
      await api.post("/api/auth/resend-verification", {
        email: effectiveUser.email,
      });
      setResendMessage(
        "If a matching account exists, we sent a new verification email."
      );
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setResendError(err.data.detail);
      } else {
        setResendError("Could not send the email. Please try again.");
      }
    } finally {
      setResendSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="space-y-4 rounded-xl border border-border bg-card p-5">
        <div>
          <h2 className="text-sm font-semibold tracking-tight">
            Account status
          </h2>
          <p className="text-xs text-muted-foreground">
            How you sign in, and whether your email has been verified.
          </p>
        </div>
        <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-2">
          <div className="space-y-0.5">
            <dt className="text-xs text-muted-foreground">Sign-in method</dt>
            <dd className="font-medium capitalize">
              {effectiveUser
                ? effectiveUser.auth_provider === "google"
                  ? "Google"
                  : "Email + password"
                : "—"}
            </dd>
          </div>
          <div className="space-y-0.5">
            <dt className="text-xs text-muted-foreground">Email verified</dt>
            <dd className="font-medium">
              {effectiveUser
                ? effectiveUser.email_verified
                  ? "Yes"
                  : "No"
                : "—"}
            </dd>
          </div>
        </dl>

        {effectiveUser && !effectiveUser.email_verified && isLocal ? (
          <div className="space-y-2 border-t border-border pt-4">
            <p className="text-sm text-muted-foreground">
              Your email is not verified yet. Resend the verification link to
              finish setup.
            </p>
            {resendMessage ? (
              <div
                role="status"
                className="rounded-md bg-emerald-500/10 p-2 text-xs text-emerald-600 dark:text-emerald-400"
              >
                {resendMessage}
              </div>
            ) : null}
            {resendError ? (
              <div
                role="alert"
                className="rounded-md bg-destructive/10 p-2 text-xs text-destructive"
              >
                {resendError}
              </div>
            ) : null}
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleResend}
              disabled={resendSubmitting}
            >
              {resendSubmitting ? "Sending..." : "Resend verification email"}
            </Button>
          </div>
        ) : null}
      </section>

      {isLocal ? (
        <form
          onSubmit={handlePasswordSubmit}
          className="space-y-4 rounded-xl border border-border bg-card p-5"
        >
          <div>
            <h2 className="text-sm font-semibold tracking-tight">
              Change password
            </h2>
            <p className="text-xs text-muted-foreground">
              Must be at least 8 characters.
            </p>
          </div>

          {pwdError ? (
            <div
              role="alert"
              className="rounded-md bg-destructive/10 p-3 text-sm text-destructive"
            >
              {pwdError}
            </div>
          ) : null}
          {pwdSuccess ? (
            <div
              role="status"
              className="rounded-md bg-emerald-500/10 p-3 text-sm text-emerald-600 dark:text-emerald-400"
            >
              {pwdSuccess}
            </div>
          ) : null}

          <div className="space-y-2">
            <label htmlFor="new_password" className="text-sm font-medium">
              New password
            </label>
            <Input
              id="new_password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="new-password"
              minLength={8}
              maxLength={128}
              disabled={pwdSubmitting}
              required
            />
          </div>

          <div className="space-y-2">
            <label htmlFor="confirm_password" className="text-sm font-medium">
              Confirm new password
            </label>
            <Input
              id="confirm_password"
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              autoComplete="new-password"
              minLength={8}
              maxLength={128}
              disabled={pwdSubmitting}
              required
            />
          </div>

          <div className="flex justify-end">
            <Button type="submit" disabled={pwdSubmitting}>
              {pwdSubmitting ? "Updating..." : "Update password"}
            </Button>
          </div>
        </form>
      ) : (
        <section className="rounded-xl border border-border bg-card p-5">
          <h2 className="text-sm font-semibold tracking-tight">Password</h2>
          <p className="mt-1 text-xs text-muted-foreground">
            You sign in with Google, so there is no password to manage here.
          </p>
        </section>
      )}
    </div>
  );
}
