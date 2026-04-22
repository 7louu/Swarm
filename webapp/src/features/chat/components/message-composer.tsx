"use client";

import { ArrowUp, Loader2 } from "lucide-react";
import {
  useCallback,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
  forwardRef,
} from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

const MAX_HEIGHT_PX = 200;

export interface MessageComposerHandle {
  focus: () => void;
  setValue: (v: string) => void;
}

interface MessageComposerProps {
  disabled?: boolean;
  isSending?: boolean;
  placeholder?: string;
  onSubmit: (message: string) => void;
  className?: string;
}

export const MessageComposer = forwardRef<
  MessageComposerHandle,
  MessageComposerProps
>(function MessageComposer(
  {
    disabled,
    isSending,
    placeholder = "Ask the swarm…",
    onSubmit,
    className,
  },
  ref
) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useImperativeHandle(ref, () => ({
    focus: () => textareaRef.current?.focus(),
    setValue: (v) => setValue(v),
  }));

  // Auto-grow logic
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_HEIGHT_PX)}px`;
  }, [value]);

  const handleSubmit = useCallback(() => {
    const trimmed = value.trim();
    if (!trimmed || disabled || isSending) return;
    onSubmit(trimmed);
    setValue("");
  }, [value, disabled, isSending, onSubmit]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const canSend = Boolean(value.trim()) && !disabled && !isSending;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        handleSubmit();
      }}
      className={cn(
        "flex items-end gap-2 rounded-2xl border border-border bg-card p-2 shadow-sm",
        "focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-ring/20",
        className
      )}
    >
      <Textarea
        ref={textareaRef}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder={placeholder}
        rows={1}
        aria-label="Message"
        className={cn(
          "min-h-9 resize-none border-0 bg-transparent px-2 py-2 text-sm shadow-none",
          "focus-visible:ring-0 focus-visible:ring-offset-0"
        )}
      />
      <Button
        type="submit"
        size="icon-sm"
        disabled={!canSend}
        aria-label="Send message"
        className="shrink-0"
      >
        {isSending ? (
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : (
          <ArrowUp className="h-4 w-4" aria-hidden="true" />
        )}
      </Button>
    </form>
  );
});
