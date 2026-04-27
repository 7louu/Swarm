"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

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
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import { ApiResponseError } from "@/lib/api";

import type { UserSkill } from "../../api";
import {
  useCreateSkillMutation,
  useUpdateSkillMutation,
} from "../../queries";

const MAX_CONTENT = 1000;
const TRIGGER_RE = /^[a-z0-9][a-z0-9-]*$/;

interface SkillFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  editTarget?: UserSkill;
}

export function SkillFormDialog({
  open,
  onOpenChange,
  editTarget,
}: SkillFormDialogProps) {
  const isEdit = Boolean(editTarget);
  const create = useCreateSkillMutation();
  const update = useUpdateSkillMutation();
  const isPending = create.isPending || update.isPending;

  const [trigger, setTrigger] = useState("");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [serverError, setServerError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    /* eslint-disable react-hooks/set-state-in-effect */
    setTrigger(editTarget?.trigger ?? "");
    setTitle(editTarget?.title ?? "");
    setContent(editTarget?.content ?? "");
    setServerError(null);
    /* eslint-enable react-hooks/set-state-in-effect */
    create.reset();
    update.reset();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const triggerValid = TRIGGER_RE.test(trigger);
  const triggerError =
    trigger.length > 0 && !triggerValid
      ? "Only lowercase letters, numbers, and hyphens. Must start with a letter or number."
      : null;
  const contentRemaining = MAX_CONTENT - content.length;
  const overLimit = contentRemaining < 0;
  const canSubmit =
    triggerValid &&
    title.trim().length > 0 &&
    content.trim().length > 0 &&
    !overLimit &&
    !isPending;

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setServerError(null);
    try {
      if (isEdit && editTarget) {
        await update.mutateAsync({
          id: editTarget.id,
          body: { trigger, title: title.trim(), content: content.trim() },
        });
      } else {
        await create.mutateAsync({
          trigger,
          title: title.trim(),
          content: content.trim(),
        });
      }
      onOpenChange(false);
    } catch (err) {
      if (err instanceof ApiResponseError) {
        setServerError(err.message);
      } else {
        setServerError("An unexpected error occurred.");
      }
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{isEdit ? "Edit skill" : "New skill"}</DialogTitle>
          <DialogDescription>
            Skills are injected into the message composer when you type{" "}
            <code className="text-xs">/trigger</code>.
          </DialogDescription>
        </DialogHeader>

        <form id="skill-form" onSubmit={handleSubmit} className="flex flex-col gap-4 py-2">
          {/* Trigger */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="skill-trigger">Trigger</Label>
            <div className="relative flex items-center">
              <span className="pointer-events-none absolute left-3 select-none text-sm text-muted-foreground">
                /
              </span>
              <Input
                id="skill-trigger"
                value={trigger}
                onChange={(e) => setTrigger(e.target.value.toLowerCase())}
                placeholder="my-skill"
                className={cn("pl-6", triggerError && "border-destructive")}
                maxLength={32}
                autoComplete="off"
                spellCheck={false}
              />
            </div>
            {triggerError ? (
              <p className="text-xs text-destructive">{triggerError}</p>
            ) : (
              <p className="text-xs text-muted-foreground">
                Lowercase letters, numbers, hyphens. Max 32 chars.
              </p>
            )}
          </div>

          {/* Title */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="skill-title">Title</Label>
            <Input
              id="skill-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Short label shown in the picker"
              maxLength={100}
            />
          </div>

          {/* Content */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="skill-content">Content</Label>
            <div className="relative">
              <Textarea
                id="skill-content"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="The text that gets inserted into the composer..."
                rows={4}
                className={cn(
                  "resize-none text-sm",
                  overLimit && "border-destructive",
                )}
              />
              <span
                className={cn(
                  "absolute bottom-2 right-3 text-[10px] tabular-nums",
                  overLimit
                    ? "text-destructive"
                    : contentRemaining <= 100
                      ? "text-amber-500"
                      : "text-muted-foreground/60",
                )}
              >
                {contentRemaining}
              </span>
            </div>
          </div>

          {serverError ? (
            <p className="text-xs text-destructive">{serverError}</p>
          ) : null}
        </form>

        <DialogFooter>
          <Button
            variant="ghost"
            onClick={() => onOpenChange(false)}
            disabled={isPending}
          >
            Cancel
          </Button>
          <Button type="submit" form="skill-form" disabled={!canSubmit}>
            {isPending ? (
              <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden />
            ) : null}
            {isEdit ? "Save changes" : "Create skill"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
