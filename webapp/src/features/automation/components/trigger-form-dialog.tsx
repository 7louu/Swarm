"use client";

import { useEffect, useState } from "react";

import { FileText, Send, Share2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { ApiResponseError } from "@/lib/api";
import { cn } from "@/lib/utils";

import { useCreateTriggerMutation } from "../queries";

interface TriggerFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const ACTION_OPTIONS = [
  {
    value: "content_generation",
    label: "Generate content draft",
    description: "Runs the content agent and creates a draft from the webhook payload.",
    icon: FileText,
  },
  {
    value: "publish_approved_drafts",
    label: "Publish all approved drafts",
    description: "Publishes every approved draft to LinkedIn immediately.",
    icon: Send,
  },
  {
    value: "linkedin_publish",
    label: "Publish a specific draft",
    description: "Publishes one approved draft identified by its ID.",
    icon: Share2,
  },
] as const;

export function TriggerFormDialog({ open, onOpenChange }: TriggerFormDialogProps) {
  const create = useCreateTriggerMutation();
  const [label, setLabel] = useState("");
  const [action, setAction] = useState("content_generation");
  const [draftId, setDraftId] = useState("");
  const [payloadText, setPayloadText] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    /* eslint-disable react-hooks/set-state-in-effect */
    setLabel("");
    setAction("content_generation");
    setDraftId("");
    setPayloadText("");
    setError(null);
    /* eslint-enable react-hooks/set-state-in-effect */
    create.reset();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!label.trim()) return;
    let payloadTemplate: Record<string, unknown> | null = null;
    if (action === "linkedin_publish") {
      if (!draftId.trim()) {
        setError("Draft ID is required for this action.");
        return;
      }
      payloadTemplate = { draft_id: draftId.trim() };
    } else if (action === "content_generation" && payloadText.trim()) {
      try {
        payloadTemplate = JSON.parse(payloadText);
      } catch {
        setError("Payload template must be valid JSON.");
        return;
      }
    }
    try {
      await create.mutateAsync({
        label: label.trim(),
        action,
        payload_template: payloadTemplate,
      });
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to create trigger");
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>New trigger</DialogTitle>
          <DialogDescription>
            Triggers fire an action when an external webhook is called.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-5">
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

          <Separator />

          <div className="space-y-2">
            <Label>Action</Label>
            <div className="space-y-2">
              {ACTION_OPTIONS.map((opt) => {
                const Icon = opt.icon;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    onClick={() => setAction(opt.value)}
                    className={cn(
                      "flex w-full items-start gap-3 rounded-lg border p-3 text-left transition-colors",
                      action === opt.value
                        ? "border-primary bg-primary/5"
                        : "border-border hover:border-primary/40 hover:bg-muted/40",
                    )}
                  >
                    <Icon className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                    <div>
                      <p className="text-sm font-medium leading-none">{opt.label}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{opt.description}</p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {action === "linkedin_publish" ? (
            <>
              <Separator />
              <div className="space-y-1.5">
                <Label htmlFor="trigger-draft-id">Draft ID</Label>
                <Input
                  id="trigger-draft-id"
                  value={draftId}
                  onChange={(e) => setDraftId(e.target.value)}
                  placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                />
                <p className="text-xs text-muted-foreground">
                  Find the draft ID in the URL on the draft detail page.
                </p>
              </div>
            </>
          ) : action === "content_generation" ? (
            <>
              <Separator />
              <div className="space-y-1.5">
                <Label htmlFor="trigger-payload">Default payload (JSON, optional)</Label>
                <Textarea
                  id="trigger-payload"
                  value={payloadText}
                  onChange={(event) => setPayloadText(event.target.value)}
                  placeholder='{"title": "...", "description": "..."}'
                  rows={4}
                />
                <p className="text-xs text-muted-foreground">
                  Merged with the request body when the webhook fires. Webhook body takes priority.
                </p>
              </div>
            </>
          ) : null}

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
              {create.isPending ? "Creating..." : "Create trigger"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}


