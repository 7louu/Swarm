"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import { WorkspaceHeader } from "@/features/workspace/components/workspace-header";
import {
  EventsTable,
  eventFilterConfigs,
} from "@/features/events/components/events-table";
import { useDetailDrawer } from "@/features/workspace/hooks/use-detail-drawer";

export default function RunsPage() {
  const { open } = useDetailDrawer();
  return (
    <div className="flex h-full flex-col">
      <WorkspaceHeader
        title="Runs"
        subtitle="History of automated runs from triggers and schedules."
      />
      <div className="px-5 py-4 md:px-8">
        <WorkspaceFilterBar
          searchPlaceholder=""
          filters={eventFilterConfigs}
        />
      </div>
      <EventsTable onRowClick={(e) => open(e.id)} />
    </div>
  );
}
