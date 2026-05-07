"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  StatusBadge,
  toneForDraftStatus,
} from "@/features/workspace/components/status-badge";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import {
  useApproveDraftMutation,
  useDraftQuery,
  useRejectDraftMutation,
} from "@/features/drafts/queries";
import { useAuth } from "@/hooks/use-auth";

export function DraftDetail({ id }: { id: string }) {
  const { data: draft, isLoading, isError } = useDraftQuery(id);
  const approve = useApproveDraftMutation(id);
  const reject = useRejectDraftMutation(id);
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);
  const [reason, setReason] = useState("");

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (isError || !draft) {
    return <div className="p-6 text-sm text-destructive">Draft not found.</div>;
  }

  const isOwner = Boolean(draft.owner_id && user?.id && draft.owner_id === user.id);
  const canModerate =
    (isAdmin || isOwner) && (draft.status === "pending" || draft.status === "draft");

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <StatusBadge
            label={humanize(draft.status)}
            tone={toneForDraftStatus(draft.status)}
          />
          <span className="text-sm text-muted-foreground">
            {humanize(draft.platform)}
          </span>
          <span className="text-xs text-muted-foreground">
            Updated {formatDate(draft.updated_at)}
          </span>
        </div>
      </div>

      <div className="rounded-md border bg-muted/30 p-4 text-sm whitespace-pre-wrap">
        {draft.content}
      </div>

      {canModerate ? (
        <div className="grid gap-4 rounded-md border p-4">
          <div className="flex gap-2">
            <Button
              type="button"
              disabled={approve.isPending}
              onClick={() => approve.mutate()}
            >
              Approve
            </Button>
          </div>
          <div className="grid gap-2">
            <Textarea
              placeholder="Reason for rejection (optional)"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
            <div className="flex justify-end">
              <Button
                type="button"
                variant="destructive"
                disabled={reject.isPending}
                onClick={() =>
                  reject.mutate(reason.trim() || undefined, {
                    onSuccess: () => setReason(""),
                  })
                }
              >
                Reject
              </Button>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
