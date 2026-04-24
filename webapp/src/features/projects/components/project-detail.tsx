"use client";

import Link from "next/link";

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
  toneForTaskStatus,
} from "@/features/workspace/components/status-badge";
import {
  useProjectQuery,
  useProjectTasksQuery,
  useUpdateProjectMutation,
} from "@/features/projects/queries";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import { formatDate, humanize } from "@/features/workspace/lib/utils";
import type { ProjectStatus } from "@/types/workspace";

const STATUSES: ProjectStatus[] = [
  "active",
  "on_hold",
  "completed",
  "archived",
];

export function ProjectDetail({ id }: { id: string }) {
  const { data: project, isLoading, isError } = useProjectQuery(id);
  const update = useUpdateProjectMutation(id);
  const tasksQuery = useProjectTasksQuery(id, "page_size=50");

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

  const tasks = tasksQuery.data?.items ?? [];
  return (
    <div className="mx-auto max-w-4xl space-y-6 p-6">
      <div className="space-y-2">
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

      <div className="grid gap-4 rounded-md border p-4">
        <div className="grid gap-2">
          <Label>Status</Label>
          <Select
            value={project.status}
            onValueChange={(value) =>
              update.mutate({ status: value as ProjectStatus })
            }
            disabled={update.isPending}
          >
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {STATUSES.map((s) => (
                <SelectItem key={s} value={s}>
                  {humanize(s)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="space-y-2">
        <h2 className="text-lg font-semibold">Tasks</h2>
        {tasksQuery.isLoading ? (
          <Skeleton className="h-24 w-full" />
        ) : (
          <div className="rounded-md border">
            <Table>
              <TableHeader>
                <TableRow>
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
                      colSpan={4}
                      className="text-center text-muted-foreground"
                    >
                      No tasks yet.
                    </TableCell>
                  </TableRow>
                ) : (
                  tasks.map((t) => (
                    <TableRow key={t.id}>
                      <TableCell className="font-medium">
                        <Link
                          href={`/workspace/projects/${id}/tasks/${t.id}`}
                          className="hover:underline"
                        >
                          {t.title}
                        </Link>
                      </TableCell>
                      <TableCell>
                        <StatusBadge
                          label={humanize(t.status)}
                          tone={toneForTaskStatus(t.status)}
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
          </div>
        )}
      </div>
    </div>
  );
}
