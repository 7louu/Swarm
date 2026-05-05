"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  StatusBadge,
  toneForPriority,
  toneForTaskStatusCategory,
} from "@/features/workspace/components/status-badge";
import { formatDate, humanize } from "@/features/workspace/lib/utils";
import {
  useTaskQuery,
  useUpdateTaskMutation,
} from "@/features/projects/queries";
import type { TaskPriority } from "@/types/workspace";

const PRIORITIES: TaskPriority[] = ["low", "medium", "high", "urgent"];

export function TaskDetail({
  idOrKey,
  cloudId,
}: {
  idOrKey: string;
  cloudId?: string;
}) {
  const { data: task, isLoading, isError } = useTaskQuery(idOrKey, cloudId);
  const update = useUpdateTaskMutation(idOrKey, cloudId);
  const [statusName, setStatusName] = useState("");

  if (isLoading) {
    return (
      <div className="space-y-4 p-6">
        <Skeleton className="h-8 w-1/2" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (isError || !task) {
    return <div className="p-6 text-sm text-destructive">Task not found.</div>;
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 p-6">
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-xs text-muted-foreground">
            {task.key}
          </span>
        </div>
        <h1 className="text-2xl font-semibold">{task.title}</h1>
        <div className="flex items-center gap-2">
          <StatusBadge
            label={task.status_name}
            tone={toneForTaskStatusCategory(task.status_category)}
          />
          <StatusBadge
            label={humanize(task.priority)}
            tone={toneForPriority(task.priority)}
          />
          <span className="text-xs text-muted-foreground">
            Due {formatDate(task.due_date)}
          </span>
        </div>
      </div>

      {task.description ? (
        <div className="rounded-md border bg-muted/30 p-4 text-sm whitespace-pre-wrap">
          {task.description}
        </div>
      ) : null}

      <div className="grid gap-4 rounded-md border p-4">
        <div className="grid gap-2">
          <Label>Transition status</Label>
          <div className="flex gap-2">
            <Input
              placeholder={`e.g. ${task.status_name}`}
              value={statusName}
              onChange={(e) => setStatusName(e.target.value)}
            />
            <Button
              type="button"
              disabled={!statusName.trim() || update.isPending}
              onClick={() =>
                update.mutate(
                  { status_name: statusName.trim() },
                  { onSuccess: () => setStatusName("") }
                )
              }
            >
              Transition
            </Button>
          </div>
          <p className="text-xs text-muted-foreground">
            Enter the target Jira workflow status (e.g. &quot;In Progress&quot;,
            &quot;Done&quot;).
          </p>
        </div>
        <div className="grid gap-2">
          <Label>Priority</Label>
          <Select
            value={task.priority}
            onValueChange={(value) =>
              update.mutate({ priority: value as TaskPriority })
            }
            disabled={update.isPending}
          >
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {PRIORITIES.map((p) => (
                <SelectItem key={p} value={p}>
                  {humanize(p)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="text-sm text-muted-foreground">
          Assignee: {task.assignee?.display_name ?? "unassigned"}
        </div>
      </div>
    </div>
  );
}
