"use client";

import { useState } from "react";
import { Copy, Loader2, Play, Plus, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import { WorkspaceHeader } from "@/features/workspace/components/workspace-header";
import {
  useTriggersQuery,
  useDeleteTriggerMutation,
  useUpdateTriggerMutation,
  useRunTriggerMutation,
} from "@/features/automation/queries";
import { TriggerFormDialog } from "@/features/automation/components/trigger-form-dialog";
import { apiUrl } from "@/lib/api";
import { ApiResponseError } from "@/lib/api";

function formatDate(value: string | null) {
  if (!value) return "-";
  return new Date(value).toLocaleString();
}

export default function TriggersPage() {
  const { data, isLoading } = useTriggersQuery();
  const [open, setOpen] = useState(false);
  const updateMut = useUpdateTriggerMutation();
  const deleteMut = useDeleteTriggerMutation();
  const runMut = useRunTriggerMutation();
  const [error, setError] = useState<string | null>(null);
  const [runningId, setRunningId] = useState<string | null>(null);

  async function copyUrl(slug: string) {
    const url = apiUrl(`/api/webhook/${slug}`);
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      // ignore
    }
  }

  async function toggleEnabled(id: string, enabled: boolean) {
    try {
      await updateMut.mutateAsync({ id, input: { enabled } });
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to update trigger");
    }
  }

  async function runNow(id: string) {
    setError(null);
    setRunningId(id);
    try {
      await runMut.mutateAsync(id);
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to run trigger");
    } finally {
      setRunningId(null);
    }
  }

  async function remove(id: string) {
    if (!confirm("Delete this trigger? Existing webhook URL will stop working.")) return;
    try {
      await deleteMut.mutateAsync(id);
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to delete trigger");
    }
  }

  return (
    <div className="flex h-full flex-col">
      <WorkspaceHeader
        title="Triggers"
        subtitle="Webhook URLs you can call to fire automated content runs."
      />
      <div className="px-5 py-4 md:px-8">
        <div className="mb-4 flex justify-end">
          <Button size="sm" onClick={() => setOpen(true)}>
            <Plus className="mr-1 h-4 w-4" /> New trigger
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
            <Skeleton className="h-12 w-full" />
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="rounded-lg border border-dashed border-border/60 p-8 text-center text-sm text-muted-foreground">
            No triggers yet. Create one to get a webhook URL you can call from any external system.
          </div>
        ) : (
          <div className="overflow-hidden rounded-lg border border-border/60">
            <table className="w-full text-sm">
              <thead className="bg-muted/40 text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 text-left">Label</th>
                  <th className="px-3 py-2 text-left">Webhook URL</th>
                  <th className="px-3 py-2 text-left">Action</th>
                  <th className="px-3 py-2 text-left">Last triggered</th>
                  <th className="px-3 py-2 text-left">Enabled</th>
                  <th className="px-3 py-2"></th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((trigger) => {
                  const url = apiUrl(`/api/webhook/${trigger.slug}`);
                  const isRunning = runningId === trigger.id;
                  return (
                    <tr key={trigger.id} className="border-t border-border/60">
                      <td className="px-3 py-2 font-medium">{trigger.label}</td>
                      <td className="px-3 py-2">
                        <div className="flex items-center gap-2">
                          <code className="truncate rounded bg-muted px-1.5 py-0.5 text-xs">
                            {url}
                          </code>
                          <Button
                            type="button"
                            size="icon"
                            variant="ghost"
                            onClick={() => copyUrl(trigger.slug)}
                            aria-label="Copy URL"
                          >
                            <Copy className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                      <td className="px-3 py-2 text-muted-foreground">{trigger.action}</td>
                      <td className="px-3 py-2 text-muted-foreground">
                        {formatDate(trigger.last_triggered_at)}
                      </td>
                      <td className="px-3 py-2">
                        <Switch
                          checked={trigger.enabled}
                          onCheckedChange={(value) => toggleEnabled(trigger.id, value)}
                        />
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            type="button"
                            size="icon"
                            variant="ghost"
                            onClick={() => runNow(trigger.id)}
                            disabled={!trigger.enabled || isRunning}
                            aria-label="Run now"
                          >
                            {isRunning ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Play className="h-3.5 w-3.5" />
                            )}
                          </Button>
                          <Button
                            type="button"
                            size="icon"
                            variant="ghost"
                            onClick={() => remove(trigger.id)}
                            aria-label="Delete trigger"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <TriggerFormDialog open={open} onOpenChange={setOpen} />
    </div>
  );
}
