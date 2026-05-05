"use client";

import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  StatusBadge,
  toneForPriority,
  toneForTaskStatusCategory,
} from "@/features/workspace/components/status-badge";
import {
  useProjectQuery,
  useProjectTasksQuery,
} from "@/features/projects/queries";
import { formatDate, humanize } from "@/features/workspace/lib/utils";

export function ProjectDetail({
  idOrKey,
  cloudId,
}: {
  idOrKey: string;
  cloudId?: string;
}) {
  const { data: project, isLoading, isError } = useProjectQuery(idOrKey, cloudId);
  const projectKey = project?.key ?? idOrKey;
  const tasksQuery = useProjectTasksQuery(projectKey, "", cloudId);

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (isError || !project) {
    return (
      <div className="p-6 text-sm text-destructive">Project not found.</div>
    );
  }

  const tasks = tasksQuery.data?.pages.flatMap((p) => p.items) ?? [];
  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6">
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs text-muted-foreground">
            {project.key}
          </span>
          {project.lead?.display_name ? (
            <span className="text-xs text-muted-foreground">
              Lead: {project.lead.display_name}
            </span>
          ) : null}
        </div>
        <h1 className="text-2xl font-semibold">{project.name}</h1>
        <div className="text-xs text-muted-foreground">
          Updated {formatDate(project.updated_at)}
        </div>
      </div>

      {project.description ? (
        <div className="rounded-md border bg-muted/30 p-4 text-sm whitespace-pre-wrap">
          {project.description}
        </div>
      ) : null}

      <div className="space-y-2">
        <h2 className="text-lg font-semibold">Tasks</h2>
        {tasksQuery.isLoading ? (
          <Skeleton className="h-24 w-full" />
        ) : (
          <div className="rounded-md border">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Key</TableHead>
                  <TableHead>Title</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Priority</TableHead>
                  <TableHead>Due</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {tasks.length === 0 ? (
                  <TableRow>
                    <TableCell
                      colSpan={5}
                      className="text-center text-muted-foreground"
                    >
                      No tasks yet.
                    </TableCell>
                  </TableRow>
                ) : (
                  tasks.map((t) => (
                    <TableRow key={t.id}>
                      <TableCell className="font-mono text-xs text-muted-foreground">
                        {t.key}
                      </TableCell>
                      <TableCell className="font-medium">
                        <Link
                          href={`/workspace/projects/${projectKey}/tasks/${t.key}`}
                          className="hover:underline"
                        >
                          {t.title}
                        </Link>
                      </TableCell>
                      <TableCell>
                        <StatusBadge
                          label={t.status_name}
                          tone={toneForTaskStatusCategory(t.status_category)}
                        />
                      </TableCell>
                      <TableCell>
                        <StatusBadge
                          label={humanize(t.priority)}
                          tone={toneForPriority(t.priority)}
                        />
                      </TableCell>
                      <TableCell className="text-muted-foreground">
                        {formatDate(t.due_date)}
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
            {tasksQuery.hasNextPage ? (
              <div className="flex justify-center p-3">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => tasksQuery.fetchNextPage()}
                  disabled={tasksQuery.isFetchingNextPage}
                >
                  {tasksQuery.isFetchingNextPage ? "Loading..." : "Load more"}
                </Button>
              </div>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
