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
  toneForPriority,
  toneForTicketStatus,
} from "@/features/workspace/components/status-badge";
import {
  formatDate,
  humanize,
} from "@/features/workspace/lib/utils";
import {
  useTicketQuery,
  useUpdateTicketMutation,
} from "@/features/tickets/queries";
import type { TicketPriority, TicketStatus } from "@/types/workspace";

const STATUSES: TicketStatus[] = ["open", "in_progress", "resolved", "closed"];
const PRIORITIES: TicketPriority[] = ["low", "medium", "high", "urgent"];

export function TicketDetail({ id }: { id: string }) {
  const { data: ticket, isLoading, isError } = useTicketQuery(id);
  const update = useUpdateTicketMutation(id);

  const [note, setNote] = useState("");

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }

  if (isError || !ticket) {
    return <div className="p-6 text-sm text-destructive">Ticket not found.</div>;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold">{ticket.title}</h1>
        <div className="flex items-center gap-2">
          <StatusBadge
            label={humanize(ticket.status)}
            tone={toneForTicketStatus(ticket.status)}
          />
          <StatusBadge
            label={humanize(ticket.priority)}
            tone={toneForPriority(ticket.priority)}
          />
          <span className="text-xs text-muted-foreground">
            Updated {formatDate(ticket.updated_at)}
          </span>
        </div>
      </div>

      {ticket.description ? (
        <div className="rounded-md border bg-muted/30 p-4 text-sm whitespace-pre-wrap">
          {ticket.description}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">No description.</p>
      )}

      <div className="grid gap-4 rounded-md border p-4">
        <div className="grid gap-2">
          <Label>Status</Label>
          <Select
            value={ticket.status}
            onValueChange={(value) =>
              update.mutate({ status: value as TicketStatus })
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
          <Label>Priority</Label>
          <Select
            value={ticket.priority}
            onValueChange={(value) =>
              update.mutate({ priority: value as TicketPriority })
            }
            disabled={update.isPending}
          >
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PRIORITIES.map((p) => (
                <SelectItem key={p} value={p}>
                  {humanize(p)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="text-sm text-muted-foreground">
          Assigned to: {ticket.assigned_to ?? "unassigned"}
        </div>
        <div className="grid gap-2">
          <Label>Append note</Label>
          <Textarea
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Add a note to the description..."
          />
          <div className="flex justify-end">
            <Button
              type="button"
              disabled={!note.trim() || update.isPending}
              onClick={() => {
                update.mutate(
                  { notes_to_append: note.trim() },
                  { onSuccess: () => setNote("") }
                );
              }}
            >
              Append
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
