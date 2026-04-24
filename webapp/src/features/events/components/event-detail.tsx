"use client";

import { Skeleton } from "@/components/ui/skeleton";
import {
  StatusBadge,
  toneForPriority,
} from "@/features/workspace/components/status-badge";
import { formatDate, humanize } from "@/features/workspace/lib/utils";
import { useEventQuery } from "@/features/events/queries";

export function EventDetail({ id }: { id: string }) {
  const { data: event, isLoading, isError } = useEventQuery(id);

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (isError || !event) {
    return <div className="p-6 text-sm text-destructive">Event not found.</div>;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold">{event.title}</h1>
        <div className="flex items-center gap-2">
          <StatusBadge
            label={humanize(event.type)}
            tone="neutral"
          />
          <StatusBadge
            label={humanize(event.priority)}
            tone={toneForPriority(event.priority)}
          />
          <span className="text-xs text-muted-foreground">
            Scheduled {formatDate(event.scheduled_at)}
          </span>
        </div>
      </div>

      {event.description ? (
        <div className="rounded-md border bg-muted/30 p-4 text-sm whitespace-pre-wrap">
          {event.description}
        </div>
      ) : null}

      {event.source_url ? (
        <a
          href={event.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-sm text-primary underline"
        >
          View source
        </a>
      ) : null}
    </div>
  );
}
