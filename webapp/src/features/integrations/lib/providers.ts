import type { LucideIcon } from "lucide-react";
import {
  Calendar,
  Kanban,
  Mail,
  MessageSquare,
  Network,
  NotebookPen,
  Share2,
} from "lucide-react";

export type IntegrationStatus = "live" | "coming_soon";
export type IntegrationCategory =
  | "social"
  | "communication"
  | "crm"
  | "productivity"
  | "calendar";
export type IntegrationAuthType = "oauth2" | "api_key" | "none";

export interface IntegrationProviderMeta {
  id: string;
  name: string;
  category: IntegrationCategory;
  status: IntegrationStatus;
  authType: IntegrationAuthType;
  description: string;
  logoSlug: string;
  icon: LucideIcon;
  accentHex: string;
  scopes: string[];
  docsUrl?: string | null;
}

export const PROVIDERS: IntegrationProviderMeta[] = [
  {
    id: "linkedin",
    name: "LinkedIn",
    category: "social",
    status: "live",
    authType: "oauth2",
    description:
      "Publish posts from approved drafts to your LinkedIn profile.",
    logoSlug: "linkedin",
    icon: Share2,
    accentHex: "#0A66C2",
    scopes: ["openid", "profile", "w_member_social"],
    docsUrl:
      "https://learn.microsoft.com/linkedin/shared/authentication/authorization-code-flow",
  },
  {
    id: "gmail",
    name: "Gmail",
    category: "communication",
    status: "coming_soon",
    authType: "oauth2",
    description: "Send and read email from your agents.",
    logoSlug: "gmail",
    icon: Mail,
    accentHex: "#EA4335",
    scopes: [],
  },
  {
    id: "slack",
    name: "Slack",
    category: "communication",
    status: "coming_soon",
    authType: "oauth2",
    description: "Post updates and fetch threads from Slack.",
    logoSlug: "slack",
    icon: MessageSquare,
    accentHex: "#4A154B",
    scopes: [],
  },
  {
    id: "hubspot",
    name: "HubSpot",
    category: "crm",
    status: "coming_soon",
    authType: "oauth2",
    description: "Sync leads and contacts with HubSpot CRM.",
    logoSlug: "hubspot",
    icon: Network,
    accentHex: "#FF7A59",
    scopes: [],
  },
  {
    id: "notion",
    name: "Notion",
    category: "productivity",
    status: "coming_soon",
    authType: "oauth2",
    description: "Pull knowledge and push notes to Notion pages.",
    logoSlug: "notion",
    icon: NotebookPen,
    accentHex: "#111827",
    scopes: [],
  },
  {
    id: "atlassian",
    name: "Atlassian",
    category: "productivity",
    status: "live",
    authType: "oauth2",
    description:
      "Sync Jira projects and tasks with your project manager agent.",
    logoSlug: "atlassian",
    icon: Kanban,
    accentHex: "#0052CC",
    scopes: [
      "read:jira-work",
      "write:jira-work",
      "read:jira-user",
      "manage:jira-project",
      "offline_access",
    ],
  },
  {
    id: "google_calendar",
    name: "Google Calendar",
    category: "calendar",
    status: "live",
    authType: "oauth2",
    description: "Read and create calendar events.",
    logoSlug: "google_calendar",
    icon: Calendar,
    accentHex: "#1A73E8",
    scopes: ["openid", "email", "https://www.googleapis.com/auth/calendar.events"],
  },
];

export function getProviderMeta(id: string): IntegrationProviderMeta | undefined {
  return PROVIDERS.find((p) => p.id === id);
}

export const CATEGORY_ORDER: IntegrationCategory[] = [
  "social",
  "communication",
  "crm",
  "productivity",
  "calendar",
];

export const CATEGORY_LABEL: Record<IntegrationCategory, string> = {
  social: "Social",
  communication: "Communication",
  crm: "CRM",
  productivity: "Productivity",
  calendar: "Calendar",
};
