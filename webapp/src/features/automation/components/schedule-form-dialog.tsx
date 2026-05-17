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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { ApiResponseError } from "@/lib/api";
import { cn } from "@/lib/utils";

import { useCreateScheduleMutation } from "../queries";
import type { ScheduleFrequency } from "../api";

const ACTION_OPTIONS = [
  {
    value: "content_generation",
    label: "Generate content draft",
    description: "Runs the content agent on a recurring schedule.",
    icon: FileText,
  },
  {
    value: "publish_approved_drafts",
    label: "Publish all approved drafts",
    description: "Publishes every approved draft to LinkedIn at this time.",
    icon: Send,
  },
  {
    value: "linkedin_publish",
    label: "Publish a specific draft",
    description: "Publishes one approved draft identified by its ID.",
    icon: Share2,
  },
] as const;
interface ScheduleFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

const DAY_OPTIONS = [
  { value: 0, label: "Monday" },
  { value: 1, label: "Tuesday" },
  { value: 2, label: "Wednesday" },
  { value: 3, label: "Thursday" },
  { value: 4, label: "Friday" },
  { value: 5, label: "Saturday" },
  { value: 6, label: "Sunday" },
];

const HOUR_OPTIONS = Array.from({ length: 24 }, (_, i) => {
  const period = i < 12 ? "AM" : "PM";
  const h12 = i === 0 ? 12 : i > 12 ? i - 12 : i;
  return { value: i, label: `${h12}:00 ${period}` };
});

function localHourToUtc(h: number): number {
  const offsetHours = Math.round(new Date().getTimezoneOffset() / 60);
  return ((h + offsetHours) % 24 + 24) % 24;
}

export function ScheduleFormDialog({ open, onOpenChange }: ScheduleFormDialogProps) {
  const create = useCreateScheduleMutation();
  const [label, setLabel] = useState("");
  const [frequency, setFrequency] = useState<ScheduleFrequency>("daily");
  const [hour, setHour] = useState(9);
  const [dayOfWeek, setDayOfWeek] = useState(0);
  const [action, setAction] = useState("content_generation");
  const [draftId, setDraftId] = useState("");
  const [payloadText, setPayloadText] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    /* eslint-disable react-hooks/set-state-in-effect */
    setLabel("");
    setFrequency("daily");
    setHour(9);
    setDayOfWeek(0);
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
    let payload: Record<string, unknown> = {};
    if (action === "linkedin_publish") {
      if (!draftId.trim()) {
        setError("Draft ID is required for this action.");
        return;
      }
      payload = { draft_id: draftId.trim() };
    } else if (action === "content_generation" && payloadText.trim()) {
      try {
        const parsed = JSON.parse(payloadText);
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
          payload = parsed as Record<string, unknown>;
        } else {
          setError("Payload must be a JSON object.");
          return;
        }
      } catch {
        setError("Payload must be valid JSON.");
        return;
      }
    }
    try {
      await create.mutateAsync({
        label: label.trim(),
        frequency,
        hour: localHourToUtc(hour),
        day_of_week: frequency === "weekly" ? dayOfWeek : null,
        action,
        payload,
      });
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to create schedule");
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>New schedule</DialogTitle>
          <DialogDescription>
            Schedules run an action automatically at a recurring time.
          </DialogDescription>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="space-y-1.5">
            <Label htmlFor="schedule-label">Label</Label>
            <Input
              id="schedule-label"
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="e.g. Daily LinkedIn publish"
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

          <Separator />

          <div className="space-y-3">
            <Label>Schedule</Label>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <p className="text-xs text-muted-foreground">Frequency</p>
                <Select
                  value={frequency}
                  onValueChange={(value) => value && setFrequency(value as ScheduleFrequency)}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="daily">Daily</SelectItem>
                    <SelectItem value="weekly">Weekly</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1.5">
                <p className="text-xs text-muted-foreground">Time (your local time)</p>
                <Select
                  value={String(hour)}
                  onValueChange={(v) => v && setHour(Number(v))}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {HOUR_OPTIONS.map((opt) => (
                      <SelectItem key={opt.value} value={String(opt.value)}>
                        {opt.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <p className="text-xs text-muted-foreground">
                  = {localHourToUtc(hour).toString().padStart(2, "0")}:00 UTC
                </p>
              </div>
            </div>
            {frequency === "weekly" ? (
              <div className="space-y-1.5">
                <p className="text-xs text-muted-foreground">Day of week</p>
                <Select
                  value={String(dayOfWeek)}
                  onValueChange={(value) => value && setDayOfWeek(Number(value))}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {DAY_OPTIONS.map((option) => (
                      <SelectItem key={option.value} value={String(option.value)}>
                        {option.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            ) : null}
          </div>

          {action === "linkedin_publish" ? (
            <>
              <Separator />
              <div className="space-y-1.5">
                <Label htmlFor="schedule-draft-id">Draft ID</Label>
                <Input
                  id="schedule-draft-id"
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
                <Label htmlFor="schedule-payload">Default payload (JSON, optional)</Label>
                <Textarea
                  id="schedule-payload"
                  value={payloadText}
                  onChange={(event) => setPayloadText(event.target.value)}
                  placeholder='{"title": "Weekly digest"}'
                  rows={4}
                />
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
              {create.isPending ? "Creating..." : "Create schedule"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
