"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { AgentDisabledBadge } from "@/features/studio/agents/components/agent-disabled-badge";
import { getAgentMeta } from "../lib/agent-meta";
import { normalizeAgentName } from "../lib/message-utils";
import type { ChatViewMessage } from "../types";
import { AgentAvatar } from "./agent-avatar";
import { AgentHandle } from "./agent-handle";
import { AgentTrailChip } from "./agent-trail-chip";
import { MarkdownContent } from "./markdown-content";
import { MessageTimestamp } from "./message-timestamp";
import { ToolCallStrip } from "./tool-call-strip";

interface AssistantMessageProps {
  message: ChatViewMessage;
}

export function AssistantMessage({ message }: AssistantMessageProps) {
  const responder = normalizeAgentName(message.agent_name);
  // For unavailable replies, the bubble represents the *original* agent the
  // user tried to reach, not the unknown_handler that produced the text. This
  // makes the disabled state recognizable at a glance (Tech Support persona,
  // grayed out, Unavailable badge) instead of looking like a generic refusal.
  const disabledAgent = message.disabled_agent ?? null;
  const persona = disabledAgent ?? responder;
  const meta = getAgentMeta(persona);
  const isDisabled = Boolean(disabledAgent);
  // Supervisor-emitted apology bubbles (hop cap, unknown intent) carry no
  // recognised specialist. Render them as a neutral system bubble — no agent
  // attribution, no trail chip — per UX 3C (never expose supervisor/router).
  const isSystemBubble = !isDisabled && persona === null;
  const trail = message.trail ?? [];

  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (typeof navigator === "undefined" || !navigator.clipboard) return;
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard write can fail when the document isn't focused or the
      // browser blocks it; silently ignore so we don't crash the bubble.
    }
  };

  if (isSystemBubble) {
    return (
      <div className="group flex">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <div className="rounded-2xl border border-border bg-muted/40 px-4 py-3 text-sm text-muted-foreground shadow-sm">
            <MarkdownContent>{message.content}</MarkdownContent>
          </div>
          <MessageTimestamp timestamp={message.timestamp} showOnHover className="px-1" />
        </div>
      </div>
    );
  }

  return (
    <div className="group flex gap-3">
      <AgentAvatar
        agent={persona}
        size="md"
        className={cn("mt-1", isDisabled && "grayscale")}
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={cn(
              "text-sm font-medium",
              isDisabled ? "text-muted-foreground" : meta.tokenClass.text,
            )}
          >
            {meta.firstName}
          </span>
          <AgentHandle agent={persona} />
          {isDisabled ? <AgentDisabledBadge size="sm" /> : null}
        </div>
        {!isDisabled && !message.provisional ? (
          <ToolCallStrip trail={trail} toolCalls={message.tool_calls} />
        ) : null}
        <div
          className={cn(
            "relative rounded-2xl rounded-tl-sm px-4 py-3 shadow-sm",
            // Left accent strip in the agent's color when not disabled.
            !isDisabled &&
              "border-l-2 border-l-current",
            isDisabled
              ? "border border-dashed border-amber-300/70 bg-amber-50/70 text-amber-950 dark:border-amber-400/40 dark:bg-amber-500/10 dark:text-amber-100"
              : cn("border border-border bg-card", meta.tokenClass.text),
          )}
        >
          <div className={cn(!isDisabled && "text-foreground")}>
            {message.provisional ? (
              <p className="text-sm leading-relaxed whitespace-pre-wrap break-words">
                {message.streaming_content ?? ""}
                <span
                  aria-hidden="true"
                  className="ml-0.5 inline-block w-[2px] h-[1em] -mb-0.5 align-middle bg-current animate-pulse"
                />
              </p>
            ) : (
              <MarkdownContent>{message.content}</MarkdownContent>
            )}
          </div>
          {isDisabled ? (
            <p className="mt-2 text-xs text-amber-900/80 dark:text-amber-200/80">
              An administrator has paused this agent. Try a different topic or
              wait until it&rsquo;s re-enabled.
            </p>
          ) : null}
          {/* Copy button — visible on hover/focus only, top-right corner. */}
          {!isDisabled && !message.provisional ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              onClick={handleCopy}
              aria-label={copied ? "Copied" : "Copy message"}
              className={cn(
                "absolute right-1.5 top-1.5 h-7 w-7 rounded-md text-muted-foreground",
                "opacity-0 transition-opacity",
                "group-hover:opacity-100 focus-visible:opacity-100",
              )}
            >
              {copied ? (
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </Button>
          ) : null}
        </div>
        {!isDisabled && trail.length >= 2 ? (
          <AgentTrailChip trail={trail} primaryAgent={responder} />
        ) : null}
        <MessageTimestamp timestamp={message.timestamp} showOnHover className="px-1" />
      </div>
    </div>
  );
}
