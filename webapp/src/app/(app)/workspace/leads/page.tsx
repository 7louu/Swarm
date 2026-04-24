"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import {
  LeadsTable,
  leadFilterConfigs,
} from "@/features/leads/components/leads-table";

export default function LeadsPage() {
  return (
    <div className="flex h-full flex-col">
      <div className="border-b px-6 py-4">
        <h1 className="text-xl font-semibold">Leads</h1>
        <p className="text-sm text-muted-foreground">
          Leads captured by your sales agent or imported manually.
        </p>
      </div>
      <div className="px-6 py-4">
        <WorkspaceFilterBar
          searchPlaceholder="Search name, email, company or notes..."
          filters={leadFilterConfigs}
        />
      </div>
      <LeadsTable />
    </div>
  );
}

