"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { Share2 } from "lucide-react";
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
  const router = useRouter();
  const isAdmin = isAdminRole(user?.role);
  const [rejectOpen, setRejectOpen] = useState(false);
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
    (isAdmin || isOwner) && draft.status === "pending_approval";
  const canPublish =
    draft.status === "approved" && draft.platform === "linkedin";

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

      {draft.status === "rejected" && draft.rejection_reason ? (
        <div className="rounded-md border border-destructive/30 bg-destructive/5 p-4">
          <p className="text-xs font-medium text-destructive mb-1">Rejection reason</p>
          <p className="text-sm text-muted-foreground">{draft.rejection_reason}</p>
        </div>
      ) : null}

      {canPublish ? (
        <div className="rounded-md border p-4">
          <Button
            type="button"
            variant="outline"
            onClick={() => router.push(`/chat?publishDraft=${draft.id}`)}
          >
            <Share2 className="mr-2 h-4 w-4" />
            Publish via Julie
          </Button>
        </div>
      ) : null}

      {canModerate ? (
        <div className="rounded-md border p-4 space-y-3">
          <div className="flex gap-2">
            <Button
              type="button"
              disabled={approve.isPending || reject.isPending}
              onClick={() => approve.mutate()}
            >
              Approve
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={approve.isPending || reject.isPending}
              onClick={() => {
                setRejectOpen(true);
              }}
            >
              Reject
            </Button>
          </div>
          {rejectOpen ? (
            <div className="grid gap-2">
              <Textarea
                placeholder="Reason for rejection (optional)"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                autoFocus
              />
              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setRejectOpen(false);
                    setReason("");
                  }}
                >
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  disabled={reject.isPending}
                  onClick={() =>
                    reject.mutate(reason.trim() || undefined, {
                      onSuccess: () => {
                        setRejectOpen(false);
                        setReason("");
                      },
                    })
                  }
                >
                  Confirm rejection
                </Button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
