"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { ApiResponseError } from "@/lib/api";

import { useCreateTriggerMutation } from "../queries";

interface TriggerFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function TriggerFormDialog({ open, onOpenChange }: TriggerFormDialogProps) {
  const create = useCreateTriggerMutation();
  const [label, setLabel] = useState("");
  const [payloadText, setPayloadText] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    /* eslint-disable react-hooks/set-state-in-effect */
    setLabel("");
    setPayloadText("");
    setError(null);
    /* eslint-enable react-hooks/set-state-in-effect */
    create.reset();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!label.trim()) return;
    let parsed: Record<string, unknown> | null = null;
    if (payloadText.trim()) {
      try {
        parsed = JSON.parse(payloadText);
      } catch {
        setError("Payload template must be valid JSON.");
        return;
      }
    }
    try {
      await create.mutateAsync({
        label: label.trim(),
        payload_template: parsed,
      });
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to create trigger");
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>New trigger</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="trigger-label">Label</Label>
            <Input
              id="trigger-label"
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="e.g. New blog post published"
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="trigger-payload">Payload template (JSON, optional)</Label>
            <Textarea
              id="trigger-payload"
              value={payloadText}
              onChange={(event) => setPayloadText(event.target.value)}
              placeholder='{"title": "...", "description": "..."}'
              rows={5}
            />
            <p className="text-xs text-muted-foreground">
              Defaults merged with the request body when the webhook is fired.
            </p>
          </div>
          {error ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/10 p-2 text-xs text-destructive">
              {error}
            </div>
          ) : null}
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={create.isPending || !label.trim()}>
              {create.isPending ? "Creating..." : "Create"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
