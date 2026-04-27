"use client";

import { useEffect, useState } from "react";
import { Check, Loader2, SlidersHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

import type { AgentPreference, TonePreset } from "../../api";
import { usePatchPreferenceMutation, usePreferencesQuery } from "../../queries";

const MAX_INSTRUCTIONS = 500;

interface ToneOption {
  value: TonePreset;
  label: string;
  description: string;
}

const TONE_OPTIONS: ToneOption[] = [
  {
    value: "formal",
    label: "Formal",
    description: "Structured, professional, no filler.",
  },
  {
    value: "casual",
    label: "Casual",
    description: "Relaxed and conversational in tone.",
  },
  {
    value: "concise",
    label: "Concise",
    description: "Short responses, bullet points preferred.",
  },
  {
    value: "detailed",
    label: "Detailed",
    description: "Thorough explanations with examples.",
  },
];

const AGENT_DISPLAY_NAMES: Record<string, string> = {
  tech_support: "Clement",
  sales: "Olivia",
  project_manager: "Marcus",
  marketing: "Sofia",
};

interface TuneAgentDrawerProps {
  agentName: string;
  accentHex: string;
  trigger?: React.ReactNode;
}

function ToneCard({
  option,
  selected,
  accentHex,
  onSelect,
}: {
  option: ToneOption;
  selected: boolean;
  accentHex: string;
  onSelect: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      role="radio"
      aria-checked={selected}
      className={cn(
        "relative flex flex-col gap-0.5 rounded-xl border px-4 py-3 text-left text-sm transition-all duration-150",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40",
        selected
          ? "border-transparent bg-foreground/5 shadow-sm"
          : "border-border/60 bg-transparent hover:bg-muted/50",
      )}
      style={
        selected
          ? { boxShadow: `0 0 0 1.5px ${accentHex}60, 0 2px 8px ${accentHex}18` }
          : undefined
      }
    >
      {selected ? (
        <span
          className="absolute right-2.5 top-2.5 flex h-4 w-4 items-center justify-center rounded-full"
          style={{ backgroundColor: accentHex }}
          aria-hidden
        >
          <Check className="h-2.5 w-2.5 text-white" strokeWidth={3} />
        </span>
      ) : null}
      <span className="font-medium leading-snug">{option.label}</span>
      <span className="text-xs leading-relaxed text-muted-foreground">
        {option.description}
      </span>
    </button>
  );
}

export function TuneAgentDrawer({
  agentName,
  accentHex,
  trigger,
}: TuneAgentDrawerProps) {
  const [open, setOpen] = useState(false);
  const { data } = usePreferencesQuery();
  const mutation = usePatchPreferenceMutation(agentName);

  const pref: AgentPreference | undefined = data?.preferences.find(
    (p) => p.agent_name === agentName,
  );

  const [tone, setTone] = useState<TonePreset | null>(pref?.tone_preset ?? null);
  const [instructions, setInstructions] = useState(
    pref?.custom_instructions ?? "",
  );
  const [saved, setSaved] = useState(false);

  // Sync form when preference data loads or drawer opens
  useEffect(() => {
    if (open) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setTone(pref?.tone_preset ?? null);
      setInstructions(pref?.custom_instructions ?? "");
      setSaved(false);
    }
  }, [open, pref?.tone_preset, pref?.custom_instructions]);

  const displayName = AGENT_DISPLAY_NAMES[agentName] ?? agentName;
  const remaining = MAX_INSTRUCTIONS - instructions.length;
  const overLimit = remaining < 0;
  const initial = displayName.charAt(0).toUpperCase();
  const isTuned = Boolean(pref?.tone_preset || pref?.custom_instructions);

  async function handleSave() {
    if (overLimit || mutation.isPending) return;
    const body: Parameters<typeof mutation.mutateAsync>[0] = {};
    body.tone_preset = tone ?? null;
    body.custom_instructions = instructions.trim() || null;
    try {
      await mutation.mutateAsync(body);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch {
      // Error surfaces via mutation.isError in footer; catch prevents
      // unhandled rejection propagation.
    }
  }

  const defaultTrigger = (
    <button
      type="button"
      onClick={() => setOpen(true)}
      className={cn(
        "group/tune relative inline-flex h-8 items-center gap-1.5 overflow-hidden rounded-full px-3 text-xs font-medium",
        "border transition-all duration-200",
        "hover:-translate-y-0.5 hover:shadow-md",
        "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40",
      )}
      style={{
        borderColor: `${accentHex}55`,
        color: accentHex,
        backgroundColor: `${accentHex}12`,
      }}
    >
      <span
        className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/30 to-transparent transition-transform duration-700 group-hover/tune:translate-x-full"
        aria-hidden
      />
      <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden />
      <span>{isTuned ? "Adjust tuning" : "Tune persona"}</span>
    </button>
  );

  return (
    <>
      {trigger ? (
        <span
          role="presentation"
          className="contents"
          onClick={() => setOpen(true)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") setOpen(true);
          }}
        >
          {trigger}
        </span>
      ) : (
        defaultTrigger
      )}
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent
          side="right"
          className="flex w-full flex-col gap-0 overflow-hidden p-0 sm:max-w-md"
        >
          {/* Animated gradient header with avatar */}
          <div
            className="relative isolate overflow-hidden border-b px-6 pb-6 pt-7"
            style={{
              background: `linear-gradient(135deg, ${accentHex}22 0%, ${accentHex}08 50%, transparent 100%)`,
            }}
          >
            <div
              className="pointer-events-none absolute -top-20 -right-12 h-48 w-48 rounded-full blur-3xl"
              style={{ backgroundColor: `${accentHex}40` }}
              aria-hidden
            />
            <div
              className="pointer-events-none absolute -bottom-24 -left-16 h-44 w-44 rounded-full blur-3xl"
              style={{ backgroundColor: `${accentHex}20` }}
              aria-hidden
            />

            <SheetHeader className="relative gap-3">
              <div className="flex items-center gap-3">
                <div
                  className="flex h-12 w-12 items-center justify-center rounded-full text-base font-semibold text-white shadow-lg ring-2 ring-white/40"
                  style={{
                    background: `linear-gradient(135deg, ${accentHex} 0%, ${accentHex}99 100%)`,
                  }}
                  aria-hidden
                >
                  {initial}
                </div>
                <div className="flex flex-col gap-0.5">
                  <SheetTitle className="text-base font-semibold leading-tight">
                    Tune {displayName}
                  </SheetTitle>
                  <span
                    className="flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wider"
                    style={{ color: accentHex }}
                  >
                    {isTuned ? (
                      <>
                        <span
                          className="inline-block h-1.5 w-1.5 rounded-full"
                          style={{ backgroundColor: accentHex }}
                          aria-hidden
                        />
                        Currently tuned
                      </>
                    ) : (
                      "Default persona"
                    )}
                  </span>
                </div>
              </div>
              <SheetDescription className="text-xs leading-relaxed">
                Shape how {displayName} responds. Tone presets and instructions
                are injected into every reply for your account.
              </SheetDescription>
            </SheetHeader>
          </div>

          <div className="flex flex-1 flex-col gap-7 overflow-y-auto px-6 py-6">
            {/* Tone section */}
            <section className="flex flex-col gap-3">
              <div className="flex flex-col gap-0.5">
                <Label className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  Tone preset
                </Label>
                <p className="text-xs text-muted-foreground/80">
                  Sets the default tone. Click again to clear.
                </p>
              </div>
              <div
                role="radiogroup"
                aria-label="Tone preset"
                className="grid grid-cols-2 gap-2"
              >
                {TONE_OPTIONS.map((opt) => (
                  <ToneCard
                    key={opt.value}
                    option={opt}
                    selected={tone === opt.value}
                    accentHex={accentHex}
                    onSelect={() =>
                      setTone((prev) => (prev === opt.value ? null : opt.value))
                    }
                  />
                ))}
              </div>
            </section>

            {/* Custom instructions section */}
            <section className="flex flex-col gap-3">
              <div className="flex flex-col gap-0.5">
                <Label
                  htmlFor="custom-instructions"
                  className="text-xs font-medium uppercase tracking-wide text-muted-foreground"
                >
                  Custom instructions
                </Label>
                <p className="text-xs text-muted-foreground/80">
                  Added verbatim into the system prompt before every conversation.
                </p>
              </div>
              <div className="relative">
                <Textarea
                  id="custom-instructions"
                  value={instructions}
                  onChange={(e) => setInstructions(e.target.value)}
                  placeholder={`Tell ${displayName} something specific — e.g. "Always respond in French" or "Reference our SLA policy"`}
                  rows={5}
                  className={cn(
                    "resize-none pr-14 text-sm leading-relaxed",
                    overLimit && "border-destructive focus-visible:ring-destructive/30",
                  )}
                />
                <span
                  className={cn(
                    "absolute bottom-2 right-3 rounded-full bg-background/80 px-1.5 py-0.5 text-[10px] tabular-nums backdrop-blur-sm transition-colors",
                    overLimit
                      ? "text-destructive"
                      : remaining <= 50
                        ? "text-amber-500"
                        : "text-muted-foreground/60",
                  )}
                >
                  {remaining}
                </span>
              </div>
            </section>
          </div>

          {/* Footer */}
          <div className="flex items-center justify-between border-t bg-muted/30 px-6 py-3">
            {mutation.isError ? (
              <p className="text-xs text-destructive">
                Failed to save. Please try again.
              </p>
            ) : saved ? (
              <span className="flex items-center gap-1.5 text-xs font-medium text-emerald-600 dark:text-emerald-400">
                <Check className="h-3.5 w-3.5" />
                Saved
              </span>
            ) : (
              <span />
            )}
            <Button
              onClick={handleSave}
              disabled={overLimit || mutation.isPending}
              size="sm"
              className="gap-1.5"
              style={
                !overLimit && !mutation.isPending
                  ? { backgroundColor: accentHex, color: "#fff" }
                  : undefined
              }
            >
              {mutation.isPending ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
              ) : (
                <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden />
              )}
              Save changes
            </Button>
          </div>
      </SheetContent>
      </Sheet>
    </>
  );
}
