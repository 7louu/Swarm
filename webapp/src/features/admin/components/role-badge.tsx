import type { UserRole } from "@/types";
import { cn } from "@/lib/utils";

const ROLE_LABEL: Record<UserRole, string> = {
  user: "User",
  admin: "Admin",
  platform_admin: "Platform admin",
};

const ROLE_CLASS: Record<UserRole, string> = {
  user: "bg-muted text-muted-foreground",
  admin: "bg-primary/15 text-primary",
  platform_admin: "bg-amber-500/15 text-amber-700 dark:text-amber-400",
};

interface RoleBadgeProps {
  role: UserRole;
  className?: string;
}

export function RoleBadge({ role, className }: RoleBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-medium",
        ROLE_CLASS[role],
        className,
      )}
    >
      {ROLE_LABEL[role]}
    </span>
  );
}
