import { cn } from "@/lib/utils";

interface SuggestionChipProps {
  label: string;
  description?: string;
  onClick: () => void;
  className?: string;
}

export function SuggestionChip({
  label,
  description,
  onClick,
  className,
}: SuggestionChipProps) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        "group flex flex-col items-start gap-1 rounded-xl border border-border bg-card p-4 text-left transition-colors",
        "hover:border-primary/50 hover:bg-card/80",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background",
        className
      )}
    >
      <span className="text-sm font-medium text-foreground group-hover:text-primary">
        {label}
      </span>
      {description ? (
        <span className="text-xs text-muted-foreground">{description}</span>
      ) : null}
    </button>
  );
}
