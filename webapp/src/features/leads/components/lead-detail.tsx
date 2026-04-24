"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import {
  StatusBadge,
  toneForLeadStatus,
} from "@/features/workspace/components/status-badge";
import { formatDate, humanize } from "@/features/workspace/lib/utils";
import {
  useLeadQuery,
  useUpdateLeadMutation,
} from "@/features/leads/queries";
import type { LeadSource, LeadStatus } from "@/types/workspace";

const STATUSES: LeadStatus[] = [
  "new",
  "contacted",
  "qualified",
  "converted",
  "lost",
];
const SOURCES: LeadSource[] = [
  "linkedin",
  "website",
  "referral",
  "event",
  "other",
];

export function LeadDetail({ id }: { id: string }) {
  const { data: lead, isLoading, isError } = useLeadQuery(id);
  const update = useUpdateLeadMutation(id);
  const [notes, setNotes] = useState("");

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (isError || !lead) {
    return <div className="p-6 text-sm text-destructive">Lead not found.</div>;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold">{lead.name}</h1>
        <div className="flex items-center gap-2">
          <StatusBadge
            label={humanize(lead.status)}
            tone={toneForLeadStatus(lead.status)}
          />
          <span className="text-xs text-muted-foreground">
            Updated {formatDate(lead.updated_at)}
          </span>
        </div>
        <div className="text-sm text-muted-foreground">
          {lead.email ?? "-"} &middot; {lead.company ?? "no company"}
        </div>
      </div>

      {lead.notes ? (
        <div className="rounded-md border bg-muted/30 p-4 text-sm whitespace-pre-wrap">
          {lead.notes}
        </div>
      ) : null}

      <div className="grid gap-4 rounded-md border p-4">
        <div className="grid gap-2">
          <Label>Status</Label>
          <Select
            value={lead.status}
            onValueChange={(value) =>
              update.mutate({ status: value as LeadStatus })
            }
            disabled={update.isPending}
          >
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {STATUSES.map((s) => (
                <SelectItem key={s} value={s}>
                  {humanize(s)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="grid gap-2">
          <Label>Source</Label>
          <Select
            value={lead.source}
            onValueChange={(value) =>
              update.mutate({ source: value as LeadSource })
            }
            disabled={update.isPending}
          >
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {SOURCES.map((s) => (
                <SelectItem key={s} value={s}>
                  {humanize(s)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="grid gap-2">
          <Label>Notes</Label>
          <Textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder={lead.notes ?? "Replace notes..."}
          />
          <div className="flex justify-end">
            <Button
              type="button"
              disabled={!notes.trim() || update.isPending}
              onClick={() =>
                update.mutate(
                  { notes: notes.trim() },
                  { onSuccess: () => setNotes("") }
                )
              }
            >
              Save notes
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
