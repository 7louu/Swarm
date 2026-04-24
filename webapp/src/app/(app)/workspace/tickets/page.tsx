"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import {
  TicketsTable,
  ticketFilterConfigs,
} from "@/features/tickets/components/tickets-table";

export default function TicketsPage() {
  return (
    <div className="flex h-full flex-col">
      <div className="border-b px-6 py-4">
        <h1 className="text-xl font-semibold">Tickets</h1>
        <p className="text-sm text-muted-foreground">
          Tickets assigned to or owned by you. Agents create tickets in chat.
        </p>
      </div>
      <div className="px-6 py-4">
        <WorkspaceFilterBar
          searchPlaceholder="Search title or description..."
          filters={ticketFilterConfigs}
        />
      </div>
      <TicketsTable />
    </div>
  );
}

