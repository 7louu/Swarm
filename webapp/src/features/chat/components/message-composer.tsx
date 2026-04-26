"use client";

import { ArrowUp, Loader2, Mic, Paperclip, Slash, Sparkles } from "lucide-react";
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

interface ComingSoonAction {
  icon: typeof Paperclip;
  label: string;
}

const COMING_SOON_ACTIONS: ComingSoonAction[] = [
  { icon: Paperclip, label: "Attach files" },
  { icon: Mic, label: "Voice input" },
  { icon: Slash, label: "Slash commands" },
  { icon: Sparkles, label: "Prompt library" },
];

export const MessageComposer = forwardRef<
  MessageComposerHandle,
  MessageComposerProps
>(function MessageComposer(
  {
    disabled,
    isSending,
    placeholder = "Ask the swarm...",
    onSubmit,
    className,
  },
  ref
) {
  const [value, setValue] = useState("");
  const [focused, setFocused] = useState(false);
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
  // Only surface the Enter hint when the field is focused and empty, so it
  // disappears the moment the user starts typing.
  const showHint = focused && value.length === 0;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        handleSubmit();
      }}
      className={cn(
        "relative flex flex-col gap-2 rounded-3xl border border-border/70 bg-card/80 p-2.5 shadow-sm backdrop-blur",
        "transition-colors focus-within:border-primary/60 focus-within:shadow-md focus-within:ring-2 focus-within:ring-ring/20",
        // Subtle gradient ring on focus to give the dynamic-island feel.
        "before:pointer-events-none before:absolute before:inset-0 before:rounded-3xl before:bg-gradient-to-br before:from-primary/0 before:via-primary/0 before:to-primary/10 before:opacity-0 focus-within:before:opacity-100 before:transition-opacity",
        className
      )}
    >
      <Textarea
        ref={textareaRef}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        disabled={disabled}
        placeholder={placeholder}
        rows={1}
        aria-label="Message"
        className={cn(
          "relative min-h-9 resize-none border-0 bg-transparent px-3 py-2 text-sm shadow-none",
          "focus-visible:ring-0 focus-visible:ring-offset-0"
        )}
      />
      <div className="relative flex items-center justify-between gap-2 px-1">
        <div className="flex items-center gap-1">
          {COMING_SOON_ACTIONS.map(({ icon: Icon, label }) => (
            <button
              key={label}
              type="button"
              disabled
              aria-label={`${label} (coming soon)`}
              title={`${label} - Coming soon`}
              className={cn(
                "inline-flex h-8 w-8 cursor-not-allowed items-center justify-center rounded-full text-muted-foreground/60",
                "hover:bg-transparent disabled:opacity-60"
              )}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <span
            className={cn(
              "text-[10px] uppercase tracking-wider text-muted-foreground/70 transition-opacity",
              showHint ? "opacity-100" : "opacity-0"
            )}
            aria-hidden={!showHint}
          >
            Enter to send
          </span>
          <Button
            type="submit"
            size="icon-sm"
            disabled={!canSend}
            aria-label="Send message"
            className="shrink-0 rounded-full"
          >
            {isSending ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <ArrowUp className="h-4 w-4" aria-hidden="true" />
            )}
          </Button>
        </div>
      </div>
    </form>
  );
});
