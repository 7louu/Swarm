"use client";

import { formatDistanceToNow } from "date-fns";
import {
  BriefcaseBusiness,
  HeartHandshake,
  LayoutDashboard,
  LifeBuoy,
} from "lucide-react";
import type { ComponentType } from "react";

import { Switch } from "@/components/ui/switch";
import type { FeatureFlag, FeatureFlagKey } from "../api";
import { useToggleFeatureFlagMutation } from "../queries";

interface PersonaMeta {
  name: string;
  description: string;
  accent: string;
  icon: ComponentType<{ className?: string }>;
}

const PERSONA_META: Record<FeatureFlagKey, PersonaMeta> = {
  agent_tech_support: {
    name: "Tech Support",
    description:
      "Diagnoses issues, opens tickets, and assists with setup questions.",
    accent: "var(--agent-tech)",
    icon: LifeBuoy,
  },
  agent_sales: {
    name: "Sales",
    description:
      "Qualifies leads, captures outreach context, and drafts follow-ups.",
    accent: "var(--agent-sales)",
    icon: HeartHandshake,
  },
  agent_project_manager: {
    name: "Project Manager",
    description:
      "Tracks projects and tasks, summarizes status, and plans next steps.",
    accent: "var(--agent-pm)",
    icon: LayoutDashboard,
  },
  agent_marketing: {
    name: "Marketing",
    description:
      "Generates content drafts and coordinates campaign artifacts.",
    accent: "var(--agent-marketing)",
    icon: BriefcaseBusiness,
  },
};

interface AgentFlagCardProps {
  flag: FeatureFlag;
}

export function AgentFlagCard({ flag }: AgentFlagCardProps) {
  const meta = PERSONA_META[flag.key];
  const toggle = useToggleFeatureFlagMutation();
  const Icon = meta.icon;

  const onToggle = (next: boolean) => {
    if (toggle.isPending) return;
    toggle.mutate({ key: flag.key, enabled: next });
  };

  const updatedLabel = (() => {
    try {
      return formatDistanceToNow(new Date(flag.updated_at), { addSuffix: true });
    } catch {
      return null;
    }
  })();

  return (
    <div
      className="group/card relative flex flex-col gap-4 overflow-hidden rounded-xl bg-card p-5 ring-1 ring-foreground/10 transition-opacity data-[muted=true]:opacity-70"
      data-muted={!flag.enabled}
    >
      <span
        aria-hidden
        className="absolute inset-y-0 left-0 w-[3px]"
        style={{ backgroundColor: meta.accent }}
      />
      <div className="flex items-start justify-between gap-4 pl-2">
        <div className="flex items-start gap-3">
          <span
            className="flex size-9 shrink-0 items-center justify-center rounded-lg"
            style={{
              backgroundColor: `color-mix(in oklab, ${meta.accent} 18%, transparent)`,
              color: meta.accent,
            }}
          >
            <Icon className="size-5" />
          </span>
          <div className="min-w-0">
            <p className="font-heading text-base font-medium leading-tight">
              {meta.name}
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              {meta.description}
            </p>
          </div>
        </div>
        <Switch
          checked={flag.enabled}
          disabled={toggle.isPending}
          onCheckedChange={onToggle}
          aria-label={`Toggle ${meta.name}`}
        />
      </div>
      <div className="flex items-center justify-between gap-2 border-t border-border/60 pl-2 pt-3 text-xs text-muted-foreground">
        <span>
          Status:{" "}
          <span
            className={
              flag.enabled
                ? "font-medium text-foreground"
                : "font-medium text-foreground/80"
            }
          >
            {flag.enabled ? "Enabled" : "Disabled"}
          </span>
        </span>
        {updatedLabel ? <span>Updated {updatedLabel}</span> : null}
      </div>
    </div>
  );
}
