"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import { WorkspaceHeader } from "@/features/workspace/components/workspace-header";
import {
  ProjectsTable,
  projectFilterConfigs,
} from "@/features/projects/components/projects-table";
import { useDetailDrawer } from "@/features/workspace/hooks/use-detail-drawer";

export default function ProjectsPage() {
  const { open } = useDetailDrawer();
  return (
    <div className="flex h-full flex-col">
      <WorkspaceHeader
        title="Projects"
        subtitle="Projects owned by you, with their tasks."
      />
      <div className="px-5 py-4 md:px-8">
        <WorkspaceFilterBar
          searchPlaceholder="Search name or description..."
          filters={projectFilterConfigs}
        />
      </div>
      <ProjectsTable onRowClick={(p) => open(p.id)} />
    </div>
  );
}

