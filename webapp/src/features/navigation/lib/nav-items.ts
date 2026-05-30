import type { LucideIcon } from "lucide-react";
import {
  Home,
  MessageSquare,
  Settings,
  ShieldCheck,
  Sparkles,
  Crown,
  Briefcase,
} from "lucide-react";
import type { UserRole } from "@/types";

export interface NavChild {
  href: string;
  label: string;
  description?: string;
  group?: string;
}

export interface NavItem {
  id: string;
  href: string;
  label: string;
  icon: LucideIcon;
  requiredRole?: UserRole;
  children?: NavChild[];
  groupedSubmenu?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: "home",
    href: "/home",
    label: "Home",
    icon: Home,
  },
  {
    id: "chat",
    href: "/chat",
    label: "Chat",
    icon: MessageSquare,
  },
  {
    id: "workspace",
    href: "/workspace",
    label: "Workspace",
    icon: Briefcase,
    groupedSubmenu: true,
    children: [
      {
        href: "/workspace",
        label: "Overview",
        description: "Counts and recent activity.",
        group: "Artifacts",
      },
      {
        href: "/workspace/tickets",
        label: "Tickets",
        description: "Support requests routed by the tech agent.",
        group: "Artifacts",
      },
      {
        href: "/workspace/leads",
        label: "Leads",
        description: "Prospects captured by the sales agent.",
        group: "Artifacts",
      },
      {
        href: "/workspace/projects",
        label: "Projects",
        description: "Projects and their tasks.",
        group: "Artifacts",
      },
      {
        href: "/workspace/drafts",
        label: "Drafts",
        description: "Content drafts pending review.",
        group: "Artifacts",
      },
      {
        href: "/workspace/automation/triggers",
        label: "Triggers",
        description: "Webhook triggers that start automated runs.",
        group: "Automation",
      },
      {
        href: "/workspace/automation/schedules",
        label: "Schedules",
        description: "Recurring schedules for automated tasks.",
        group: "Automation",
      },
      {
        href: "/workspace/automation/runs",
        label: "Runs",
        description: "History of automated runs.",
        group: "Automation",
      },
    ],
  },
  {
    id: "studio",
    href: "/studio/agents",
    label: "Studio",
    icon: Sparkles,
    children: [
      {
        href: "/studio/agents",
        label: "Agents",
        description: "Meet your AI team.",
      },
      {
        href: "/studio/integrations",
        label: "Integrations",
        description: "Connect LinkedIn and more.",
      },
      {
        href: "/studio/skills",
        label: "Skills",
        description: "Reusable slash-command snippets.",
      },
    ],
  },
  {
    id: "settings",
    href: "/settings/profile",
    label: "Settings",
    icon: Settings,
    children: [
      {
        href: "/settings/profile",
        label: "Profile",
        description: "Avatar and display name.",
      },
      {
        href: "/settings/preferences",
        label: "Preferences",
        description: "Theme and primary focus.",
      },
      {
        href: "/settings/security",
        label: "Security",
        description: "Password and email.",
      },
    ],
  },
  {
    id: "admin",
    href: "/admin",
    label: "Admin",
    icon: ShieldCheck,
    requiredRole: "admin",
    children: [
      {
        href: "/admin",
        label: "Dashboard",
        description: "Team overview and usage.",
      },
      {
        href: "/users",
        label: "Users",
        description: "Manage team members.",
      },
    ],
  },
  {
    id: "platform",
    href: "/roles",
    label: "Platform",
    icon: Crown,
    requiredRole: "platform_admin",
    children: [
      {
        href: "/roles",
        label: "Roles",
        description: "Promote and demote members.",
      },
      {
        href: "/flags",
        label: "Feature flags",
        description: "Toggle experimental features.",
      },
      {
        href: "/docs",
        label: "Docs",
        description: "Internal engineering reference.",
      },
    ],
  },
];

const ROLE_RANK: Record<UserRole, number> = {
  user: 0,
  admin: 1,
  platform_admin: 2,
};

export function hasRole(userRole: UserRole | undefined, required?: UserRole) {
  if (!required) return true;
  if (!userRole) return false;
  return ROLE_RANK[userRole] >= ROLE_RANK[required];
}

export function isActiveItem(item: NavItem, pathname: string): boolean {
  if (item.children) {
    return item.children.some((c) => pathname.startsWith(c.href));
  }
  return pathname === item.href || pathname.startsWith(`${item.href}/`);
}
