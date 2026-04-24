"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import { WorkspaceHeader } from "@/features/workspace/components/workspace-header";
import {
  LeadsTable,
  leadFilterConfigs,
} from "@/features/leads/components/leads-table";
import { useDetailDrawer } from "@/features/workspace/hooks/use-detail-drawer";

export default function LeadsPage() {
  const { open } = useDetailDrawer();
  return (
    <div className="flex h-full flex-col">
      <WorkspaceHeader
        title="Leads"
        subtitle="Leads captured by your sales agent or imported manually."
      />
      <div className="px-5 py-4 md:px-8">
        <WorkspaceFilterBar
          searchPlaceholder="Search name, email, company or notes..."
          filters={leadFilterConfigs}
        />
      </div>
      <LeadsTable onRowClick={(l) => open(l.id)} />
    </div>
  );
}

