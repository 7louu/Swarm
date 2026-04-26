"use client";

import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useAuth } from "@/hooks/use-auth";

/**
 * Soft modal that surfaces when the silent refresh flow has failed and the
 * client received an `auth:expired` event. Crucially does NOT navigate away
 * on its own — the user stays on the current page (preserving any composer
 * draft) and chooses when to sign in again.
 */
export function SessionExpiredModal() {
  const { sessionExpired, dismissSessionExpired } = useAuth();
  const router = useRouter();

  return (
    <Dialog
      open={sessionExpired}
      onOpenChange={(open) => {
        if (!open) dismissSessionExpired();
      }}
    >
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Session expired</DialogTitle>
          <DialogDescription>
            Your session has timed out. Sign in again to keep working — your
            current draft and tabs are preserved.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter className="gap-2 sm:gap-2">
          <Button
            variant="ghost"
            onClick={() => dismissSessionExpired()}
          >
            Stay here
          </Button>
          <Button
            onClick={() => {
              dismissSessionExpired();
              const from =
                typeof window !== "undefined"
                  ? window.location.pathname + window.location.search
                  : "/";
              router.push(`/login?from=${encodeURIComponent(from)}`);
            }}
          >
            Sign in
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
