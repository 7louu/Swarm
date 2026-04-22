import { cn } from "@/lib/utils";
import { SuggestionChip } from "./suggestion-chip";

interface Suggestion {
  label: string;
  description?: string;
  prompt: string;
}

const DEFAULT_SUGGESTIONS: readonly Suggestion[] = [
  {
    label: "Brief me on a project",
    description: "Status, risks, next steps",
    prompt: "Give me a status briefing on our active projects.",
  },
  {
    label: "Draft marketing copy",
    description: "A short social post",
    prompt: "Draft a short social post announcing a new feature.",
  },
  {
    label: "Technical deep-dive",
    description: "Ask a support question",
    prompt: "Walk me through how our authentication flow works.",
  },
  {
    label: "Qualify a lead",
    description: "Sales conversation",
    prompt: "Help me qualify a lead I just received.",
  },
];

interface EmptyStateProps {
  onSelectPrompt: (prompt: string) => void;
  className?: string;
}

export function EmptyState({ onSelectPrompt, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "mx-auto flex w-full max-w-2xl flex-col items-center gap-8 px-4 py-12 text-center",
        className
      )}
    >
      <div className="flex flex-col items-center gap-3">
        <h1 className="font-heading text-3xl font-semibold tracking-tight md:text-4xl">
          Swarm
        </h1>
        <p className="max-w-md text-sm text-muted-foreground md:text-base">
          Your AI team, one conversation.
        </p>
      </div>
      <div className="grid w-full grid-cols-1 gap-3 sm:grid-cols-2">
        {DEFAULT_SUGGESTIONS.map((s) => (
          <SuggestionChip
            key={s.label}
            label={s.label}
            description={s.description}
            onClick={() => onSelectPrompt(s.prompt)}
          />
        ))}
      </div>
    </div>
  );
}
