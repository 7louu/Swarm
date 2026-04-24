"use client";

import Link from "next/link";
import { Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

import type { AgentProfile } from "../api";

interface AgentPersonaCardProps {
  profile: AgentProfile;
}

function chatDeepLink(agent: string, prompt: string): string {
  const qs = new URLSearchParams({ agent, prompt });
  return `/chat?${qs.toString()}`;
}

export function AgentPersonaCard({ profile }: AgentPersonaCardProps) {
  const initial = profile.first_name.charAt(0).toUpperCase();

  return (
    <Card className="group relative flex w-full flex-col gap-5 overflow-hidden p-6 transition-all duration-200 hover:-translate-y-0.5 hover:border-border hover:shadow-[0px_8px_20px_rgba(26,26,30,0.06)]">
      {/* Accent spotlight */}
      <div
        aria-hidden
        className="pointer-events-none absolute -top-20 -right-20 h-40 w-40 rounded-full opacity-30 blur-3xl transition-opacity duration-300 group-hover:opacity-50"
        style={{ backgroundColor: profile.accent_hex }}
      />

      {/* Header: portrait + identity */}
      <div className="relative flex items-center gap-4">
        <div
          className="flex h-14 w-14 items-center justify-center rounded-full text-lg font-semibold text-white shadow-sm transition-transform duration-200 group-hover:scale-105"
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
            style={{ color: profile.accent_hex }}
          >
            {profile.role}
          </span>
        </div>
      </div>

      {/* Capabilities */}
      <div>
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
        <div>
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
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Tools
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {profile.tools.map((tool) => (
              <Badge
                key={tool.name}
                variant="outline"
                title={tool.description}
                className="font-mono text-[10px]"
              >
                {tool.name}
              </Badge>
            ))}
          </div>
        </div>
      ) : null}

      {/* Sample prompts: "Try in chat" deep-links */}
      {profile.sample_prompts.length > 0 ? (
        <div className="mt-auto flex flex-col gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Try in chat
          </h3>
          <div className="flex flex-col gap-1.5">
            {profile.sample_prompts.slice(0, 2).map((prompt) => (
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
            ))}
          </div>
        </div>
      ) : null}
    </Card>
  );
}
