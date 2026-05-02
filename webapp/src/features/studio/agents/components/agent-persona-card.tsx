"use client";

import Link from "next/link";
import { Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

import type { AgentProfile } from "../api";
import { usePreferencesQuery } from "../../queries";
import { TuneAgentDrawer } from "../../tuning/components/tune-agent-drawer";
import { AgentDisabledBadge } from "./agent-disabled-badge";

interface AgentPersonaCardProps {
  profile: AgentProfile;
}

function chatDeepLink(agent: string, prompt: string): string {
  const qs = new URLSearchParams({ agent, prompt });
  return `/chat?${qs.toString()}`;
}

export function AgentPersonaCard({ profile }: AgentPersonaCardProps) {
  const initial = profile.first_name.charAt(0).toUpperCase();
  const disabled = !profile.enabled;
  const { data: prefsData } = usePreferencesQuery();
  const pref = prefsData?.preferences.find((p) => p.agent_name === profile.name);
  const isTuned = Boolean(pref?.tone_preset || pref?.custom_instructions);

  return (
    <Card
      data-disabled={disabled || undefined}
      aria-disabled={disabled || undefined}
      className={cn(
        "group relative flex w-full flex-col gap-5 overflow-hidden p-6 transition-all duration-200",
        disabled
          ? "border-dashed bg-muted/30"
          : "hover:-translate-y-0.5 hover:border-border hover:shadow-[0px_8px_20px_rgba(26,26,30,0.06)]",
      )}
    >
      {/* Accent spotlight */}
      <div
        aria-hidden
        className={cn(
          "pointer-events-none absolute -top-20 -right-20 h-40 w-40 rounded-full blur-3xl transition-opacity duration-300",
          disabled
            ? "opacity-0"
            : "opacity-30 group-hover:opacity-50",
        )}
        style={{ backgroundColor: profile.accent_hex }}
      />

      {disabled ? (
        <div className="absolute right-4 top-4 z-10">
          <AgentDisabledBadge />
        </div>
      ) : null}

      {/* Header: portrait + identity */}
      <div
        className={cn(
          "relative flex items-center gap-4",
          disabled && "opacity-60",
        )}
      >
        <div
          className={cn(
            "flex h-14 w-14 items-center justify-center rounded-full text-lg font-semibold text-white shadow-sm transition-transform duration-200",
            disabled ? "grayscale" : "group-hover:scale-105",
          )}
          style={{
            background: `linear-gradient(135deg, ${profile.accent_hex} 0%, ${profile.accent_hex}99 100%)`,
          }}
          aria-hidden
        >
          {initial}
        </div>
        <div className="flex flex-col">
          <span className="font-heading text-lg font-semibold leading-tight">
            {profile.first_name}
          </span>
          <span
            className="text-sm font-medium"
            style={{ color: disabled ? undefined : profile.accent_hex }}
          >
            {profile.role}
          </span>
        </div>
      </div>

      {disabled ? (
        <p className="rounded-md border border-amber-200/70 bg-amber-50/80 px-3 py-2 text-xs leading-relaxed text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
          {profile.first_name} is currently paused by an administrator. New
          conversations will be answered with an unavailability notice until
          the agent is re-enabled.
        </p>
      ) : null}

      {/* Capabilities */}
      <div className={cn(disabled && "opacity-60")}>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          What {profile.first_name} does
        </h3>
        <ul className="flex flex-col gap-1.5 text-sm">
          {profile.capabilities.map((cap) => (
            <li key={cap} className="flex items-start gap-2">
              <span
                className="mt-1.5 block h-1 w-1 shrink-0 rounded-full"
                style={{ backgroundColor: profile.accent_hex }}
                aria-hidden
              />
              <span>{cap}</span>
            </li>
          ))}
        </ul>
      </div>

      {/* Example tasks */}
      {profile.example_tasks.length > 0 ? (
        <div className={cn(disabled && "opacity-60")}>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Example tasks
          </h3>
          <ul className="flex flex-col gap-1 text-sm text-muted-foreground">
            {profile.example_tasks.map((task) => (
              <li key={task}>“{task}”</li>
            ))}
          </ul>
        </div>
      ) : null}

      {/* Tools */}
      {profile.tools.length > 0 ? (
        <div className={cn(disabled && "opacity-60")}>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Tools
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {profile.tools.map((tool) => (
              <Tooltip key={tool.name}>
                <TooltipTrigger asChild>
                  <Badge
                variant="outline"
                className="cursor-default font-mono text-[10px]"
              >
                {tool.name}
              </Badge>
                </TooltipTrigger>
                <TooltipContent>{tool.description}</TooltipContent>
              </Tooltip>
            ))}
          </div>
        </div>
      ) : null}

      {/* Footer actions */}
      <div className="mt-auto flex items-center justify-between gap-2">
        {isTuned ? (
          <span
            className="flex items-center gap-1 text-xs font-medium"
            style={{ color: profile.accent_hex }}
          >
            <span
              className="inline-block h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: profile.accent_hex }}
              aria-hidden
            />
            Tuned
          </span>
        ) : (
          <span />
        )}
        {!disabled ? (
          <TuneAgentDrawer
            agentName={profile.name}
            accentHex={profile.accent_hex}
          />
        ) : null}
      </div>

      {/* Sample prompts: "Try in chat" deep-links */}
      {profile.sample_prompts.length > 0 ? (
        <div className="flex flex-col gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Try in chat
          </h3>
          <div className="flex flex-col gap-1.5">
            {profile.sample_prompts.slice(0, 2).map((prompt) =>
              disabled ? (
                <Tooltip key={prompt}>
                  <TooltipTrigger asChild>
                    <span
                  aria-disabled="true"
                  className={cn(
                    buttonVariants({ variant: "outline", size: "sm" }),
                    "pointer-events-none h-auto cursor-not-allowed justify-start whitespace-normal py-2 text-left opacity-60",
                  )}
                >
                  <Sparkles
                    className="mr-2 h-3 w-3 shrink-0"
                    aria-hidden
                  />
                  <span className="text-xs leading-snug">{prompt}</span>
                </span>
                  </TooltipTrigger>
                  <TooltipContent>{profile.first_name} is currently unavailable</TooltipContent>
                </Tooltip>
              ) : (
                <Link
                  key={prompt}
                  href={chatDeepLink(profile.name, prompt)}
                  className={cn(
                    buttonVariants({ variant: "outline", size: "sm" }),
                    "h-auto justify-start whitespace-normal py-2 text-left",
                  )}
                >
                  <Sparkles
                    className="mr-2 h-3 w-3 shrink-0"
                    style={{ color: profile.accent_hex }}
                    aria-hidden
                  />
                  <span className="text-xs leading-snug">{prompt}</span>
                </Link>
              ),
            )}
          </div>
        </div>
      ) : null}
    </Card>
  );
}
