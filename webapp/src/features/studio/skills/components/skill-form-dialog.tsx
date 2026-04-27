"use client";

import { useEffect, useState } from "react";
import { Loader2, Sparkles, Wand2 } from "lucide-react";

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
      <DialogContent className="overflow-hidden p-0 sm:max-w-lg">
        {/* Animated gradient header */}
        <div className="relative isolate overflow-hidden border-b bg-gradient-to-br from-primary/15 via-primary/5 to-transparent px-6 pb-5 pt-6">
          <div
            className="pointer-events-none absolute -top-16 -right-12 h-40 w-40 rounded-full bg-primary/20 blur-3xl"
            aria-hidden
          />
          <div
            className="pointer-events-none absolute -bottom-20 -left-10 h-36 w-36 rounded-full bg-primary/10 blur-3xl"
            aria-hidden
          />
          <DialogHeader className="relative">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary/15 text-primary ring-1 ring-primary/20">
                <Wand2 className="h-4 w-4" aria-hidden />
              </span>
              <DialogTitle className="text-base font-semibold">
                {isEdit ? "Edit skill" : "Create a new skill"}
              </DialogTitle>
            </div>
            <DialogDescription className="pl-10 text-xs leading-relaxed">
              Skills expand into your message when you type{" "}
              <code className="rounded bg-muted px-1 py-0.5 font-mono text-[11px]">
                /trigger
              </code>{" "}
              in the composer.
            </DialogDescription>
          </DialogHeader>
        </div>

        <form
          id="skill-form"
          onSubmit={handleSubmit}
          className="flex flex-col gap-5 px-6 pb-2 pt-5"
        >
          {/* Trigger */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="skill-trigger" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Trigger
            </Label>
            <div
              className={cn(
                "group flex items-center rounded-lg border bg-background ring-offset-background transition-all",
                "focus-within:border-primary/60 focus-within:ring-2 focus-within:ring-ring/20",
                triggerError && "border-destructive/60 focus-within:border-destructive/60 focus-within:ring-destructive/20",
              )}
            >
              <span className="flex h-9 select-none items-center pl-3 pr-1 font-mono text-sm font-semibold text-primary/80">
                /
              </span>
              <input
                id="skill-trigger"
                value={trigger}
                onChange={(e) => setTrigger(e.target.value.toLowerCase())}
                placeholder="run-pnpm-on-lint"
                maxLength={32}
                autoComplete="off"
                spellCheck={false}
                className="h-9 flex-1 bg-transparent pr-3 font-mono text-sm outline-none placeholder:text-muted-foreground/40"
              />
              <span className="pr-3 text-[10px] tabular-nums text-muted-foreground/60">
                {trigger.length}/32
              </span>
            </div>
            <p
              className={cn(
                "text-[11px] leading-relaxed transition-colors",
                triggerError ? "text-destructive" : "text-muted-foreground/80",
              )}
            >
              {triggerError ??
                "Lowercase letters, numbers, and hyphens. Must start with a letter or number."}
            </p>
          </div>

          {/* Title */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="skill-title" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Title
            </Label>
            <Input
              id="skill-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Run pnpm lint"
              maxLength={100}
              className="h-9"
            />
          </div>

          {/* Content */}
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="skill-content" className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              Content
            </Label>
            <div className="relative">
              <Textarea
                id="skill-content"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="The text that gets inserted into the composer when you select this skill..."
                rows={5}
                className={cn(
                  "resize-none pr-12 text-sm leading-relaxed",
                  overLimit && "border-destructive/60 focus-visible:ring-destructive/20",
                )}
              />
              <span
                className={cn(
                  "absolute bottom-2 right-3 rounded-full bg-background/80 px-1.5 py-0.5 text-[10px] tabular-nums backdrop-blur-sm transition-colors",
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

          {/* Live preview */}
          {(triggerValid || title.trim() || content.trim()) ? (
            <div className="flex flex-col gap-1.5">
              <Label className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Preview
              </Label>
              <div className="flex items-center gap-3 rounded-lg border bg-muted/40 px-3 py-2 text-sm transition-all">
                <span className="shrink-0 font-mono text-xs font-semibold text-primary">
                  /{trigger || "trigger"}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium leading-tight">
                    {title.trim() || "Skill title"}
                  </span>
                  <span className="block truncate text-[11px] text-muted-foreground">
                    {content.trim() || "Content preview..."}
                  </span>
                </span>
                <Sparkles className="h-3.5 w-3.5 shrink-0 text-primary/60" aria-hidden />
              </div>
            </div>
          ) : null}

          {serverError ? (
            <div className="rounded-md border border-destructive/40 bg-destructive/5 px-3 py-2 text-xs text-destructive">
              {serverError}
            </div>
          ) : null}
        </form>

        <DialogFooter className="border-t bg-muted/30 px-6 py-3">
          <Button
            variant="ghost"
            onClick={() => onOpenChange(false)}
            disabled={isPending}
            size="sm"
          >
            Cancel
          </Button>
          <Button
            type="submit"
            form="skill-form"
            disabled={!canSubmit}
            size="sm"
            className="gap-1.5"
          >
            {isPending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
            ) : (
              <Wand2 className="h-3.5 w-3.5" aria-hidden />
            )}
            {isEdit ? "Save changes" : "Create skill"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
