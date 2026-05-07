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
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { ApiResponseError } from "@/lib/api";

import { useCreateScheduleMutation } from "../queries";
import type { ScheduleFrequency } from "../api";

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

export function ScheduleFormDialog({ open, onOpenChange }: ScheduleFormDialogProps) {
  const create = useCreateScheduleMutation();
  const [label, setLabel] = useState("");
  const [frequency, setFrequency] = useState<ScheduleFrequency>("daily");
  const [hour, setHour] = useState(9);
  const [dayOfWeek, setDayOfWeek] = useState(0);
  const [payloadText, setPayloadText] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    /* eslint-disable react-hooks/set-state-in-effect */
    setLabel("");
    setFrequency("daily");
    setHour(9);
    setDayOfWeek(0);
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
    if (payloadText.trim()) {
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
        hour,
        day_of_week: frequency === "weekly" ? dayOfWeek : null,
        payload,
      });
      onOpenChange(false);
    } catch (err) {
      setError(err instanceof ApiResponseError ? err.message : "Failed to create schedule");
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>New schedule</DialogTitle>
        </DialogHeader>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="schedule-label">Label</Label>
            <Input
              id="schedule-label"
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              required
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div className="space-y-1.5">
              <Label>Frequency</Label>
              <Select
                value={frequency}
                onValueChange={(value) => setFrequency(value as ScheduleFrequency)}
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
              <Label htmlFor="schedule-hour">Hour (UTC, 0-23)</Label>
              <Input
                id="schedule-hour"
                type="number"
                min={0}
                max={23}
                value={hour}
                onChange={(event) => setHour(Number(event.target.value))}
                required
              />
            </div>
          </div>
          {frequency === "weekly" ? (
            <div className="space-y-1.5">
              <Label>Day of week</Label>
              <Select
                value={String(dayOfWeek)}
                onValueChange={(value) => setDayOfWeek(Number(value))}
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
          <div className="space-y-1.5">
            <Label htmlFor="schedule-payload">Payload (JSON, optional)</Label>
            <Textarea
              id="schedule-payload"
              value={payloadText}
              onChange={(event) => setPayloadText(event.target.value)}
              placeholder='{"title": "Weekly digest"}'
              rows={5}
            />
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
