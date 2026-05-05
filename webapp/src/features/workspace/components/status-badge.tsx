import { cn } from "@/lib/utils";

type Tone = "neutral" | "info" | "success" | "warning" | "danger" | "muted";

const TONE_CLASSES: Record<Tone, string> = {
  neutral: "bg-neutral-200 text-neutral-900 dark:bg-neutral-800 dark:text-neutral-100",
  info: "bg-blue-100 text-blue-900 dark:bg-blue-900/40 dark:text-blue-200",
  success: "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/40 dark:text-emerald-200",
  warning: "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-200",
  danger: "bg-rose-100 text-rose-900 dark:bg-rose-900/40 dark:text-rose-200",
  muted: "bg-neutral-100 text-neutral-500 dark:bg-neutral-900 dark:text-neutral-400",
};

export function StatusBadge({
  label,
  tone = "neutral",
  className,
}: {
  label: string;
  tone?: Tone;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium",
        TONE_CLASSES[tone],
        className
      )}
    >
      {label}
    </span>
  );
}

export function toneForTicketStatus(status: string): Tone {
  switch (status) {
    case "open":
      return "info";
    case "in_progress":
      return "warning";
    case "resolved":
      return "success";
    case "closed":
      return "muted";
    default:
      return "neutral";
  }
}

export function toneForPriority(priority: string): Tone {
  switch (priority) {
    case "low":
      return "muted";
    case "medium":
      return "neutral";
    case "high":
      return "warning";
    case "urgent":
      return "danger";
    default:
      return "neutral";
  }
}

export function toneForLeadStatus(status: string): Tone {
  switch (status) {
    case "new":
      return "info";
    case "contacted":
      return "neutral";
    case "qualified":
      return "warning";
    case "converted":
      return "success";
    case "lost":
      return "danger";
    default:
      return "neutral";
  }
}

export function toneForTaskStatusCategory(category: string): Tone {
  switch (category) {
    case "new":
      return "neutral";
    case "indeterminate":
      return "info";
    case "done":
      return "success";
    default:
      return "neutral";
  }
}

export function toneForDraftStatus(status: string): Tone {
  switch (status) {
    case "pending":
    case "draft":
      return "neutral";
    case "approved":
      return "info";
    case "scheduled":
      return "warning";
    case "published":
      return "success";
    case "rejected":
    case "failed":
      return "danger";
    default:
      return "neutral";
  }
}
