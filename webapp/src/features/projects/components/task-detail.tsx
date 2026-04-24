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
  toneForTaskStatus,
} from "@/features/workspace/components/status-badge";
import {
  formatDate,
  humanize,
  isAdminRole,
} from "@/features/workspace/lib/utils";
import {
  useTaskQuery,
  useUpdateTaskMutation,
} from "@/features/projects/queries";
import { useAuth } from "@/hooks/use-auth";
import type { TaskPriority, TaskStatus } from "@/types/workspace";

const STATUSES: TaskStatus[] = ["todo", "in_progress", "done", "blocked"];
const PRIORITIES: TaskPriority[] = ["low", "medium", "high", "urgent"];

export function TaskDetail({ id }: { id: string }) {
  const { data: task, isLoading, isError } = useTaskQuery(id);
  const update = useUpdateTaskMutation(id);
  const { user } = useAuth();
  const isAdmin = isAdminRole(user?.role);
  const [assignedTo, setAssignedTo] = useState("");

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
        <h1 className="text-2xl font-semibold">{task.title}</h1>
        <div className="flex items-center gap-2">
          <StatusBadge
            label={humanize(task.status)}
            tone={toneForTaskStatus(task.status)}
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
          <Label>Status</Label>
          <Select
            value={task.status}
            onValueChange={(value) =>
              update.mutate({ status: value as TaskStatus })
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
        {isAdmin ? (
          <div className="grid gap-2">
            <Label>Reassign (admin only)</Label>
            <div className="flex gap-2">
              <Input
                placeholder={task.assigned_to ?? "email or name"}
                value={assignedTo}
                onChange={(e) => setAssignedTo(e.target.value)}
              />
              <Button
                type="button"
                disabled={!assignedTo.trim() || update.isPending}
                onClick={() =>
                  update.mutate(
                    { assigned_to: assignedTo.trim() },
                    { onSuccess: () => setAssignedTo("") }
                  )
                }
              >
                Assign
              </Button>
            </div>
          </div>
        ) : (
          <div className="text-sm text-muted-foreground">
            Assigned to: {task.assigned_to ?? "unassigned"}
          </div>
        )}
      </div>
    </div>
  );
}
