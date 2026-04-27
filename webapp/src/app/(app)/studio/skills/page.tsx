"use client";

import { SkillsPanel } from "@/features/studio/skills/components/skills-panel";

export default function SkillsStudioPage() {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 p-6 pt-24 md:p-10 md:pt-28">
      <header className="flex flex-col gap-1 animate-in fade-in-0 slide-in-from-bottom-2 duration-300 motion-reduce:animate-none">
        <h1 className="font-heading text-2xl font-semibold tracking-tight md:text-3xl">
          Skills
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          Save reusable snippets. Type{" "}
          <span className="font-mono text-xs">/trigger</span> in Chat to expand
          them instantly into the composer.
        </p>
      </header>
      <SkillsPanel />
    </div>
  );
}
