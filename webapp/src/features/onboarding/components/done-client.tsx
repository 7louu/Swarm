"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiResponseError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import type { User } from "@/types";

export function DoneClient() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const hasRun = useRef(false);

  useEffect(() => {
    if (hasRun.current) {
      return;
    }
    hasRun.current = true;

    (async () => {
      try {
        await api.patch<User>("/api/auth/me", {
          onboarding_completed: true,
        });
        await refresh();
        router.replace("/home");
      } catch (err) {
        if (err instanceof ApiResponseError) {
          setError(err.data.detail);
        } else {
          setError("Could not finish onboarding. Please try again.");
        }
      }
    })();
  }, [refresh, router]);

  return (
    <div className="space-y-4 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">
        You&apos;re all set
      </h1>
      {error ? (
        <>
          <p className="text-sm text-destructive">{error}</p>
          <Button onClick={() => window.location.reload()}>Retry</Button>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">
          Taking you to your workspace...
        </p>
      )}
    </div>
  );
}
