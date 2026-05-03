"use client";

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, MessageSquare, Pencil, Trash2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { useSavedFlash } from "../queries";
import { formatSessionDate } from "../lib/message-utils";

interface SessionListItemProps {
  sessionId: string;
  createdAt: string;
  title?: string;
  isActive: boolean;
  isCollapsed?: boolean;
  onSelect: () => void;
  onDelete: () => void;
  onRename?: (title: string) => void;
}

export function SessionListItem({
  sessionId,
  createdAt,
  title,
  isActive,
  isCollapsed = false,
  onSelect,
  onDelete,
  onRename,
}: SessionListItemProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [inputValue, setInputValue] = useState("");

  // Brief checkmark flash after the agent completes a turn (Phase C). The
  // value is gated by `isActive` so the indicator only shows on the
  // session the user is currently viewing.
  const savedFlashQuery = useSavedFlash(isActive ? sessionId : null);
  const showSavedFlash = isActive && Boolean(savedFlashQuery.data);

  const label = title ?? `Chat ${sessionId.slice(0, 6)}`;

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const trimmed = inputValue.trim();
      if (trimmed) {
        onRename?.(trimmed);
      }
      setIsEditing(false);
    } else if (e.key === "Escape") {
      setIsEditing(false);
    }
  };

  if (isCollapsed) {
    return (
      <Tooltip>
        <TooltipTrigger asChild>
          <button
        type="button"
        onClick={onSelect}
        aria-label={label}
        className={cn(
          "flex h-9 w-9 items-center justify-center rounded-md transition-colors",
          isActive
            ? "bg-primary/15 text-primary"
            : "text-muted-foreground hover:bg-muted hover:text-foreground",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        )}
      >
        <MessageSquare className="h-4 w-4" aria-hidden="true" />
      </button>
        </TooltipTrigger>
        <TooltipContent side="right">{label}</TooltipContent>
      </Tooltip>
    );
  }

  return (
    <div
      className={cn(
        "group relative flex items-center gap-2 rounded-md transition-colors",
        isActive ? "bg-primary/10" : "hover:bg-sidebar-accent"
      )}
    >
      {isEditing ? (
        <input
          autoFocus
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
          onBlur={() => setIsEditing(false)}
          aria-label="Rename session"
          className={cn(
            "flex-1 min-w-0 px-3 py-2 text-sm bg-transparent",
            "outline-none ring-2 ring-ring rounded-md",
            "text-foreground"
          )}
        />
      ) : (
        <>
          <button
            type="button"
            onClick={onSelect}
            className={cn(
              "flex min-w-0 flex-1 flex-col items-start gap-0.5 px-3 py-2 text-left",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring rounded-md"
            )}
          >
            <span
              className={cn(
                "w-full truncate text-sm",
                isActive ? "font-medium text-primary" : "text-foreground"
              )}
            >
              {label}
            </span>
            <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
              {formatSessionDate(createdAt)}
              <AnimatePresence>
                {showSavedFlash ? (
                  <motion.span
                    key="saved"
                    initial={{ opacity: 0, scale: 0.8 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.8 }}
                    transition={{ duration: 0.18, ease: "easeOut" }}
                    className="inline-flex items-center gap-1 text-muted-foreground"
                    aria-label="Saved"
                  >
                    <Check className="h-3 w-3" aria-hidden="true" />
                    <span>Saved</span>
                  </motion.span>
                ) : null}
              </AnimatePresence>
            </span>
          </button>
          {onRename ? (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              onClick={(e) => {
                e.stopPropagation();
                setInputValue(label);
                setIsEditing(true);
              }}
              aria-label={`Rename ${label}`}
              className="opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100"
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          ) : null}
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            onClick={(e) => {
              e.stopPropagation();
              onDelete();
            }}
            aria-label={`Delete ${label}`}
            className="mr-1 opacity-0 transition-opacity group-hover:opacity-100 focus-visible:opacity-100"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          </Button>
        </>
      )}
    </div>
  );
}
