"use client";

import { useState } from "react";
import { Pencil, Plus, Slash, Trash2, Wand2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { cn } from "@/lib/utils";

import type { UserSkill } from "../../api";
import { useDeleteSkillMutation, useSkillsQuery } from "../../queries";
import { SkillFormDialog } from "./skill-form-dialog";

const MAX_SKILLS = 20;

export function SkillsPanel() {
  const { data, isLoading, isError } = useSkillsQuery();
  const deleteSkill = useDeleteSkillMutation();

  const [formOpen, setFormOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<UserSkill | undefined>();
  const [deleteTarget, setDeleteTarget] = useState<UserSkill | undefined>();

  const skills = data?.skills ?? [];
  const total = skills.length;
  const atLimit = total >= MAX_SKILLS;

  function openCreate() {
    setEditTarget(undefined);
    setFormOpen(true);
  }

  function openEdit(skill: UserSkill) {
    setEditTarget(skill);
    setFormOpen(true);
  }

  async function confirmDelete() {
    if (!deleteTarget) return;
    try {
      await deleteSkill.mutateAsync(deleteTarget.id);
      setDeleteTarget(undefined);
    } catch {
      // Mutation error state surfaces inline below; rejection is handled here
      // to prevent unhandled promise rejection from bubbling out of the click.
    }
  }

  if (isLoading) {
    return (
      <div className="flex flex-col gap-3">
        {Array.from({ length: 3 }).map((_, i) => (
          <Skeleton key={i} className="h-16 rounded-xl" />
        ))}
      </div>
    );
  }

  if (isError) {
    return (
      <p className="text-sm text-destructive">
        Failed to load skills. Please refresh.
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      {/* Toolbar */}
      <div className="flex items-center justify-between gap-4">
        <p className="text-sm text-muted-foreground">
          {total} / {MAX_SKILLS} skills
        </p>
        <Tooltip>
          <TooltipTrigger asChild>
            <span className="inline-flex">
              <Button
          size="sm"
          onClick={openCreate}
          disabled={atLimit}
          className="gap-1.5"
          style={atLimit ? { pointerEvents: "none" } : undefined}
        >
          <Plus className="h-3.5 w-3.5" aria-hidden />
          New skill
        </Button>
            </span>
          </TooltipTrigger>
          {atLimit ? (
            <TooltipContent>Maximum of {MAX_SKILLS} skills reached</TooltipContent>
          ) : null}
        </Tooltip>
      </div>

      {skills.length === 0 ? (
        <EmptyState onAdd={openCreate} />
      ) : (
        <div className="flex flex-col gap-2">
          {skills.map((skill) => (
            <SkillRow
              key={skill.id}
              skill={skill}
              onEdit={openEdit}
              onDelete={setDeleteTarget}
            />
          ))}
        </div>
      )}

      <SkillFormDialog
        open={formOpen}
        onOpenChange={setFormOpen}
        editTarget={editTarget}
      />

      {/* Delete confirm */}
      <Dialog
        open={Boolean(deleteTarget)}
        onOpenChange={(open) => {
          if (!open) setDeleteTarget(undefined);
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete skill</DialogTitle>
            <DialogDescription>
              Are you sure you want to delete{" "}
              <span className="font-mono text-sm font-medium">
                /{deleteTarget?.trigger}
              </span>
              ? This cannot be undone.
            </DialogDescription>
          </DialogHeader>
          {deleteSkill.isError ? (
            <p className="text-xs text-destructive">
              Failed to delete. Please try again.
            </p>
          ) : null}
          <DialogFooter>
            <Button
              variant="ghost"
              onClick={() => setDeleteTarget(undefined)}
              disabled={deleteSkill.isPending}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              onClick={confirmDelete}
              disabled={deleteSkill.isPending}
            >
              Delete
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

interface SkillRowProps {
  skill: UserSkill;
  onEdit: (s: UserSkill) => void;
  onDelete: (s: UserSkill) => void;
}

function SkillRow({ skill, onEdit, onDelete }: SkillRowProps) {
  return (
    <Card className="group flex items-start gap-4 px-4 py-3 transition-all duration-150 hover:border-border hover:shadow-sm">
      <Badge
        variant="outline"
        className="mt-0.5 shrink-0 font-mono text-[11px] font-medium"
      >
        /{skill.trigger}
      </Badge>
      <div className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="text-sm font-medium leading-tight">{skill.title}</span>
        <span className="truncate text-xs text-muted-foreground">
          {skill.content}
        </span>
      </div>
      <div className="flex shrink-0 items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={`Edit /${skill.trigger}`}
          onClick={() => onEdit(skill)}
        >
          <Pencil className="h-3.5 w-3.5" aria-hidden />
        </Button>
        <Button
          variant="ghost"
          size="icon-sm"
          aria-label={`Delete /${skill.trigger}`}
          className="text-destructive hover:bg-destructive/10 hover:text-destructive"
          onClick={() => onDelete(skill)}
        >
          <Trash2 className="h-3.5 w-3.5" aria-hidden />
        </Button>
      </div>
    </Card>
  );
}

function EmptyState({ onAdd }: { onAdd: () => void }) {
  return (
    <div
      className={cn(
        "flex flex-col items-center gap-4 rounded-2xl border border-dashed py-14 px-6 text-center",
        "animate-in fade-in-0 slide-in-from-bottom-2 duration-300 motion-reduce:animate-none",
      )}
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted">
        <Slash className="h-5 w-5 text-muted-foreground" aria-hidden />
      </div>
      <div className="flex flex-col gap-1">
        <p className="font-medium">No skills yet</p>
        <p className="max-w-xs text-sm text-muted-foreground">
          Skills let you type{" "}
          <span className="font-mono text-xs">/trigger</span> in Chat to
          instantly expand saved snippets into the composer.
        </p>
      </div>
      <Button size="sm" onClick={onAdd} className="gap-1.5">
        <Wand2 className="h-3.5 w-3.5" aria-hidden />
        Create your first skill
      </Button>
    </div>
  );
}
