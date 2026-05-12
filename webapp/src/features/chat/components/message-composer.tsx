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
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import type { UserSkill } from "@/features/studio/api";
import { SlashSkillPicker } from "./slash-skill-picker";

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
  skills?: UserSkill[];
}

interface ComingSoonAction {
  icon: typeof Paperclip;
  label: string;
}

const COMING_SOON_ACTIONS: ComingSoonAction[] = [
  { icon: Paperclip, label: "Attach files" },
  { icon: Mic, label: "Voice input" },
  { icon: Sparkles, label: "Prompt library" },
];

/** Extract the slash query at the cursor: the portion after the last `/`. */
function getSlashQuery(
  text: string,
  cursorPos: number,
): { query: string; slashIndex: number } | null {
  const before = text.slice(0, cursorPos);
  const slashIndex = before.lastIndexOf("/");
  if (slashIndex === -1) return null;
  // Only treat it as a slash command if the character before `/` is whitespace
  // or `/` is at the start of the text.
  if (slashIndex > 0 && !/\s/.test(before[slashIndex - 1])) return null;
  const query = before.slice(slashIndex + 1);
  // Stop treating it as a slash command once the user types a space.
  if (query.includes(" ")) return null;
  return { query, slashIndex };
}

/** Split text into plain and /trigger segments for the highlight overlay. */
function getHighlightSegments(
  text: string,
): Array<{ text: string; highlight: boolean }> {
  const result: Array<{ text: string; highlight: boolean }> = [];
  const re = /((?:^|\s)\/[a-z0-9][a-z0-9-]*)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = re.exec(text)) !== null) {
    const full = m[0];
    const start = m.index;
    const leadLen = full.match(/^(\s+)/)?.[1].length ?? 0;
    if (start > last) result.push({ text: text.slice(last, start), highlight: false });
    if (leadLen > 0) result.push({ text: full.slice(0, leadLen), highlight: false });
    result.push({ text: full.slice(leadLen), highlight: true });
    last = start + full.length;
  }
  if (last < text.length) result.push({ text: text.slice(last), highlight: false });
  return result;
}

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
    skills = [],
  },
  ref
) {
  const [value, setValue] = useState("");
  const [cursorPos, setCursorPos] = useState(0);
  const [focused, setFocused] = useState(false);
  const [slashState, setSlashState] = useState<{
    query: string;
    slashIndex: number;
  } | null>(null);
  const [pickerIndex, setPickerIndex] = useState(0);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const highlightRef = useRef<HTMLDivElement>(null);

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

  // Keep highlight overlay scroll in sync with textarea scroll
  useEffect(() => {
    const el = textareaRef.current;
    const hl = highlightRef.current;
    if (!el || !hl) return;
    const sync = () => { hl.scrollTop = el.scrollTop; };
    el.addEventListener("scroll", sync);
    return () => el.removeEventListener("scroll", sync);
  }, []);

  // Recompute slash state on every value change
  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const newValue = e.target.value;
    setValue(newValue);
    const cursor = e.target.selectionStart ?? newValue.length;
    setCursorPos(cursor);
    const slash = getSlashQuery(newValue, cursor);
    setSlashState(slash);
    setPickerIndex(0);
  };

  const closePicker = useCallback(() => setSlashState(null), []);

  const applySkill = useCallback(
    (skill: UserSkill) => {
      if (!slashState) return;
      const before = value.slice(0, slashState.slashIndex);
      const after = value.slice(
        slashState.slashIndex + 1 + slashState.query.length,
      );
      // Keep the visible token as `/trigger` (with trailing space). The
      // expansion to skill.content happens on submit.
      const insertion = `/${skill.trigger} `;
      const newValue = before + insertion + after;
      const newCursor = before.length + insertion.length;
      setValue(newValue);
      setSlashState(null);
      setTimeout(() => {
        const el = textareaRef.current;
        if (!el) return;
        el.focus();
        el.setSelectionRange(newCursor, newCursor);
      }, 0);
    },
    [slashState, value],
  );

  // Filtered skills for the picker (needed for keyboard nav)
  const filteredSkills = slashState
    ? skills.filter(
        (s) =>
          s.trigger.startsWith(slashState.query.toLowerCase()) ||
          s.title.toLowerCase().includes(slashState.query.toLowerCase()),
      )
    : [];

  const handleSubmit = useCallback(() => {
    const trimmed = value.trim();
    if (!trimmed || disabled || isSending) return;
    // Expand /trigger tokens to their content. A token is `/word` preceded
    // by whitespace or string start, with the word matching a known skill
    // trigger exactly.
    const triggerMap = new Map(skills.map((s) => [s.trigger, s.content]));
    const expanded = trimmed.replace(
      /(^|\s)\/([a-z0-9][a-z0-9-]*)/g,
      (match, lead: string, trigger: string) => {
        const content = triggerMap.get(trigger);
        return content !== undefined ? `${lead}${content}` : match;
      },
    );
    onSubmit(expanded);
    setValue("");
    setSlashState(null);
  }, [value, disabled, isSending, onSubmit, skills]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (slashState && filteredSkills.length > 0) {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setPickerIndex((i) => (i + 1) % filteredSkills.length);
        return;
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setPickerIndex(
          (i) => (i - 1 + filteredSkills.length) % filteredSkills.length,
        );
        return;
      }
      if (e.key === "Enter" || e.key === "Tab") {
        e.preventDefault();
        applySkill(filteredSkills[pickerIndex]);
        return;
      }
      if (e.key === "Escape") {
        e.preventDefault();
        closePicker();
        return;
      }
    }

    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const canSend = Boolean(value.trim()) && !disabled && !isSending;
  const showHint = focused && value.length === 0;
  const pickerVisible = slashState !== null && filteredSkills.length > 0;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        handleSubmit();
      }}
      className={cn(
        "relative flex flex-col gap-2 rounded-[28px] border border-black/25 bg-card/85 p-3 shadow-[0_1px_2px_rgba(0,0,0,0.04),0_4px_16px_-8px_rgba(0,0,0,0.08)] backdrop-blur-md dark:border-white/20",
        "transition-all duration-200 ease-out",
        "focus-within:border-primary/50 focus-within:shadow-[0_1px_2px_rgba(0,0,0,0.04),0_8px_28px_-12px_rgba(0,0,0,0.18)] focus-within:ring-2 focus-within:ring-primary/15",
        "before:pointer-events-none before:absolute before:inset-0 before:rounded-[28px] before:bg-gradient-to-br before:from-primary/0 before:via-primary/0 before:to-primary/[0.06] before:opacity-0 focus-within:before:opacity-100 before:transition-opacity before:duration-300",
        className
      )}
    >
      {pickerVisible ? (
        <SlashSkillPicker
          skills={skills}
          query={slashState!.query}
          selectedIndex={pickerIndex}
          onSelect={applySkill}
        />
      ) : null}

      <div className="relative">
        {/* Highlight overlay — sits behind the textarea and colours /trigger tokens */}
        <div
          ref={highlightRef}
          aria-hidden
          className="pointer-events-none absolute inset-0 select-none overflow-hidden whitespace-pre-wrap break-words px-3 py-3 text-sm leading-5"
        >
          {getHighlightSegments(value).map((seg, i) =>
            seg.highlight ? (
              <span
                key={i}
                className="rounded-sm bg-primary/10 text-primary"
              >
                {seg.text}
              </span>
            ) : (
              <span key={i}>{seg.text}</span>
            ),
          )}
        </div>
        <Textarea
          ref={textareaRef}
          value={value}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          onFocus={() => setFocused(true)}
          onBlur={() => {
            setFocused(false);
            // Delay so onMouseDown on picker items fires first
            setTimeout(() => closePicker(), 150);
          }}
          onSelect={(e) => {
            setCursorPos((e.target as HTMLTextAreaElement).selectionStart ?? 0);
          }}
          disabled={disabled}
          placeholder={placeholder}
          rows={1}
          aria-label="Message"
          className={cn(
            "relative min-h-[80px] resize-none border-0 bg-transparent px-3 py-3 text-sm leading-5 shadow-none",
            "focus-visible:ring-0 focus-visible:ring-offset-0",
            value && "text-transparent",
          )}
          style={{ caretColor: "var(--foreground)" }}
        />
      </div>
      <div className="relative flex items-center justify-between gap-2 px-1.5 pb-0.5">
        <div className="flex items-center gap-0.5">
          {/* Slash skills button */}
          <Tooltip>
            <TooltipTrigger asChild>
              <button
            type="button"
            disabled={skills.length === 0}
            onClick={() => {
              if (skills.length === 0) return;
              const el = textareaRef.current;
              if (!el) return;
              const pos = cursorPos;
              const before = value.slice(0, pos);
              const after = value.slice(pos);
              const newVal =
                before.length > 0 && !/\s$/.test(before)
                  ? before + " /" + after
                  : before + "/" + after;
              setValue(newVal);
              const newCursor = newVal.length - after.length;
              setSlashState({ query: "", slashIndex: newCursor - 1 });
              setPickerIndex(0);
              setTimeout(() => {
                el.focus();
                el.setSelectionRange(newCursor, newCursor);
              }, 0);
            }}
            aria-label={
              skills.length === 0
                ? "Skills (create skills in Studio to enable)"
                : "Insert skill"
            }
            className={cn(
              "inline-flex h-8 w-8 cursor-pointer items-center justify-center rounded-full text-muted-foreground/70 transition-colors",
              "hover:bg-muted/70 hover:text-foreground disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-muted-foreground/70",
            )}
          >
            <Slash className="h-4 w-4" aria-hidden="true" />
          </button>
            </TooltipTrigger>
            <TooltipContent side="top">
              {skills.length === 0 ? "Create skills in Studio to enable" : "Insert skill"}
            </TooltipContent>
          </Tooltip>

          {COMING_SOON_ACTIONS.map(({ icon: Icon, label }) => (
            <Tooltip key={label}>
              <TooltipTrigger asChild>
                <button
              type="button"
              disabled
              aria-label={`${label} (coming soon)`}
              className={cn(
                "inline-flex h-8 w-8 cursor-not-allowed items-center justify-center rounded-full text-muted-foreground/60 transition-colors",
                "hover:bg-transparent disabled:opacity-50"
              )}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
            </button>
              </TooltipTrigger>
              <TooltipContent side="top">{label} - Coming soon</TooltipContent>
            </Tooltip>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <span
            className={cn(
              "hidden text-[10px] uppercase tracking-[0.12em] text-muted-foreground/60 transition-opacity sm:inline",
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
            className={cn(
              "h-9 w-9 shrink-0 rounded-full transition-all duration-200",
              canSend && "scale-100 shadow-sm",
              !canSend && "scale-95 opacity-60"
            )}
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
