"use client";

import { WorkspaceFilterBar } from "@/features/workspace/components/filter-bar";
import {
  ProjectsTable,
  projectFilterConfigs,
} from "@/features/projects/components/projects-table";

export default function ProjectsPage() {
  return (
    <div className="flex h-full flex-col">
      <div className="border-b px-6 py-4">
        <h1 className="text-xl font-semibold">Projects</h1>
        <p className="text-sm text-muted-foreground">
          Projects owned by you, with their tasks.
        </p>
      </div>
      <div className="px-6 py-4">
        <WorkspaceFilterBar
          searchPlaceholder="Search name or description..."
          filters={projectFilterConfigs}
        />
      </div>
      <ProjectsTable />
    </div>
  );
}

