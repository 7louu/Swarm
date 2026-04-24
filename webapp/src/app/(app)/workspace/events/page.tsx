"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import {
  EventsTable,
  eventFilterConfigs,
} from "@/features/events/components/events-table";

export default function EventsPage() {
  return (
    <div className="flex h-full flex-col">
      <div className="border-b px-6 py-4">
        <h1 className="text-xl font-semibold">Events</h1>
        <p className="text-sm text-muted-foreground">
          Events tracked by the marketing agent.
        </p>
      </div>
      <div className="px-6 py-4">
        <WorkspaceFilterBar
          searchPlaceholder=""
          filters={eventFilterConfigs}
        />
      </div>
      <EventsTable />
    </div>
  );
}

