import { cn } from "@/lib/utils";

interface UserStatusPillProps {
  isActive: boolean;
  emailVerified: boolean;
  deletedAt?: string | null;
  className?: string;
}

export function UserStatusPill({
  isActive,
  emailVerified,
  deletedAt,
  className,
}: UserStatusPillProps) {
  let label = "Active";
  let classes = "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400";

  if (deletedAt) {
    label = "Deleted";
    classes = "bg-destructive/15 text-destructive";
  } else if (!isActive) {
    label = "Inactive";
    classes = "bg-muted text-muted-foreground";
  } else if (!emailVerified) {
    label = "Unverified";
    classes = "bg-amber-500/15 text-amber-700 dark:text-amber-400";
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-medium",
        classes,
        className,
      )}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden />
      {label}
    </span>
  );
}
