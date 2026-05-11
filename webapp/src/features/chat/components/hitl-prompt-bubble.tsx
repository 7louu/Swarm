"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";
import { Send } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface HitlPromptBubbleProps {
  question: string;
  onSubmit: (response: string) => void;
  onDismiss: () => void;
  disabled?: boolean;
  className?: string;
}

/**
 * Inline clarification prompt rendered when the supervisor pauses the
 * graph on an "unknown" intent. Replaces the MessageComposer until the
 * user either answers (resume) or dismisses (client-side phase reset
 * only — the backend interrupt remains pending in the checkpointer until
 * the next reload re-surfaces it).
 *
 * Styled as a neutral assistant-side bubble: no agent avatar, no trail
 * chip, no sender label. Matches the visual language of an internal
 * system message.
 */
export function HitlPromptBubble({
  question,
  onSubmit,
  onDismiss,
  disabled,
  className,
}: HitlPromptBubbleProps) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    textareaRef.current?.focus();
  }, []);

  const adjustHeight = useCallback(() => {
    const ta = textareaRef.current;
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = `${Math.min(ta.scrollHeight, 128)}px`;
  }, []);

  useEffect(() => {
    adjustHeight();
  }, [value, adjustHeight]);

  const handleSubmit = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSubmit(trimmed);
    setValue("");
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const canSubmit = value.trim().length > 0 && !disabled;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2, ease: "easeOut" }}
      className={cn("flex justify-start", className)}
      role="region"
      aria-label="Clarification request"
    >
      <div className="flex w-full max-w-[90%] flex-col gap-2 rounded-2xl rounded-bl-sm border border-border bg-muted/40 px-4 py-3 shadow-sm sm:max-w-[85%]">
        <p className="whitespace-pre-wrap text-sm text-foreground">{question}</p>
        <div className="flex items-end gap-2">
          <textarea
            ref={textareaRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Add a bit more detail..."
            rows={1}
            disabled={disabled}
            className="flex-1 resize-none rounded-md border border-border bg-background px-3 py-2 text-sm placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
            style={{ maxHeight: 128 }}
          />
          <Button
            type="button"
            size="icon"
            onClick={handleSubmit}
            disabled={!canSubmit}
            aria-label="Send clarification"
            className="h-9 w-9 shrink-0"
          >
            <Send className="h-4 w-4" />
          </Button>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          disabled={disabled}
          className="self-start text-xs text-muted-foreground underline-offset-2 hover:text-foreground hover:underline disabled:opacity-60"
        >
          Dismiss
        </button>
      </div>
    </motion.div>
  );
}
