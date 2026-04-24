"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import { WorkspaceHeader } from "@/features/workspace/components/workspace-header";
import {
  TicketsTable,
  ticketFilterConfigs,
} from "@/features/tickets/components/tickets-table";
import { useDetailDrawer } from "@/features/workspace/hooks/use-detail-drawer";

export default function TicketsPage() {
  const { open } = useDetailDrawer();
  return (
    <div className="flex h-full flex-col">
      <WorkspaceHeader
        title="Tickets"
        subtitle="Tickets assigned to or owned by you. Agents create tickets in chat."
      />
      <div className="px-5 py-4 md:px-8">
        <WorkspaceFilterBar
          searchPlaceholder="Search title or description..."
          filters={ticketFilterConfigs}
        />
      </div>
      <TicketsTable onRowClick={(t) => open(t.id)} />
    </div>
  );
}

