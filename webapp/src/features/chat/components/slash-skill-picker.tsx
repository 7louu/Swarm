"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import type { UserSkill } from "@/features/studio/api";

interface SlashSkillPickerProps {
  skills: UserSkill[];
  query: string;
  selectedIndex: number;
  onSelect: (skill: UserSkill) => void;
}

export function SlashSkillPicker({
  skills,
  query,
  selectedIndex,
  onSelect,
}: SlashSkillPickerProps) {
  const filtered = skills.filter(
    (s) =>
      s.trigger.startsWith(query.toLowerCase()) ||
      s.title.toLowerCase().includes(query.toLowerCase()),
  );

  const listRef = useRef<HTMLUListElement>(null);

  // Scroll selected item into view
  useEffect(() => {
    const el = listRef.current?.querySelector<HTMLLIElement>(
      `[data-index="${selectedIndex}"]`,
    );
    el?.scrollIntoView({ block: "nearest" });
  }, [selectedIndex]);

  if (filtered.length === 0) return null;

  return (
    <div
      role="listbox"
      aria-label="Skill suggestions"
      className={cn(
        "absolute bottom-full left-0 right-0 mb-2 z-50",
        "rounded-xl border border-border/70 bg-card/95 shadow-lg backdrop-blur",
        "animate-in fade-in-0 slide-in-from-bottom-2 duration-150",
      )}
    >
      <ul ref={listRef} className="max-h-52 overflow-y-auto py-1">
        {filtered.map((skill, i) => (
          <li
            key={skill.id}
            data-index={i}
            role="option"
            aria-selected={i === selectedIndex}
            onMouseDown={(e) => {
              e.preventDefault();
              onSelect(skill);
            }}
            className={cn(
              "flex cursor-pointer select-none items-center gap-3 px-3 py-2 text-sm transition-colors",
              i === selectedIndex
                ? "bg-accent text-accent-foreground"
                : "hover:bg-muted/60",
            )}
          >
            <span className="shrink-0 font-mono text-xs font-semibold text-primary">
              /{skill.trigger}
            </span>
            <span className="min-w-0">
              <span className="block leading-tight">{skill.title}</span>
              <span className="block truncate text-[11px] text-muted-foreground">
                {skill.content}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
