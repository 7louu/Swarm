"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { WorkspaceHeader } from "@/features/workspace/components/workspace-header";
import {
  useSchedulesQuery,
  useUpdateScheduleMutation,
  useDeleteScheduleMutation,
} from "@/features/automation/queries";
import { ScheduleFormDialog } from "@/features/automation/components/schedule-form-dialog";
import { ApiResponseError } from "@/lib/api";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function formatDate(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString();
}

function utcHourToLocal(h: number): number {
  const offsetHours = Math.round(new Date().getTimezoneOffset() / 60);
  return ((h - offsetHours) % 24 + 24) % 24;
}

function describeCadence(
  frequency: "daily" | "weekly",
  hour: number,
  dayOfWeek: number | null,
) {
  const localH = utcHourToLocal(hour).toString().padStart(2, "0");
  const utcH = hour.toString().padStart(2, "0");
  const time = `${localH}:00 local (${utcH}:00 UTC)`;
  if (frequency === "daily") return `Daily at ${time}`;
  return `Weekly, ${dayOfWeek != null ? DAYS[dayOfWeek] : "Mon"} at ${time}`;
}

export default function SchedulesPage() {
  const { data, isLoading } = useSchedulesQuery();
  const [open, setOpen] = useState(false);
  const updateMut = useUpdateScheduleMutation();
  const deleteMut = useDeleteScheduleMutation();
  const [error, setError] = useState<string | null>(null);

  async function toggleEnabled(id: string, enabled: boolean) {
    try {
      await updateMut.mutateAsync({ id, input: { enabled } });
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to update schedule");
    }
  }

  async function remove(id: string) {
    if (!confirm("Delete this schedule?")) return;
    try {
      await deleteMut.mutateAsync(id);
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to delete schedule");
    }
  }

  return (
    <div className="flex h-full flex-col">
      <WorkspaceHeader
        title="Schedules"
        subtitle="Recurring automated runs at fixed times."
      />
      <div className="px-5 py-4 md:px-8">
        <div className="mb-4 flex justify-end">
          <Button size="sm" onClick={() => setOpen(true)}>
            <Plus className="mr-1 h-4 w-4" /> New schedule
          </Button>
        </div>
        {error ? (
          <div className="mb-3 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
            {error}
          </div>
        ) : null}
        {isLoading ? (
          <div className="space-y-2">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border/60 p-8 text-center text-sm text-muted-foreground">
            No schedules yet. Create one to run content generation on a cadence.
          </div>
        ) : (
          <div className="overflow-hidden rounded-lg border border-border/60">
            <table className="w-full text-sm">
              <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 text-left">Label</th>
                  <th className="px-3 py-2 text-left">Cadence</th>
                  <th className="px-3 py-2 text-left">Next run</th>
                  <th className="px-3 py-2 text-left">Last run</th>
                  <th className="px-3 py-2 text-left">Enabled</th>
                  <th className="px-3 py-2"></th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((schedule) => (
                  <tr key={schedule.id} className="border-t border-border/60">
                    <td className="px-3 py-2 font-medium">{schedule.label}</td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {describeCadence(schedule.frequency, schedule.hour, schedule.day_of_week)}
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {formatDate(schedule.next_run_at)}
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {formatDate(schedule.last_run_at)}
                    </td>
                    <td className="px-3 py-2">
                      <Switch
                        checked={schedule.enabled}
                        onCheckedChange={(value) => toggleEnabled(schedule.id, value)}
                      />
                    </td>
                    <td className="px-3 py-2 text-right">
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        onClick={() => remove(schedule.id)}
                        aria-label="Delete schedule"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <ScheduleFormDialog open={open} onOpenChange={setOpen} />
    </div>
  );
}
