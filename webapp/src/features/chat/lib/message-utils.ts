import { formatDistanceToNow, format, isToday, isYesterday } from "date-fns";
import type { AgentName } from "@/types";

const KNOWN_AGENTS: readonly AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

export function normalizeAgentName(
  name: string | null | undefined
): AgentName | null {
  if (!name) return null;
  const lower = name.toLowerCase();
  return (KNOWN_AGENTS as readonly string[]).includes(lower)
    ? (lower as AgentName)
    : null;
}

export function formatRelative(timestamp: string | null | undefined): string {
  if (!timestamp) return "";
  try {
    const date = new Date(timestamp);
    return formatDistanceToNow(date, { addSuffix: true });
  } catch {
    return "";
  }
}

export function formatSessionDate(timestamp: string): string {
  try {
    const date = new Date(timestamp);
    if (isToday(date)) return format(date, "HH:mm");
    if (isYesterday(date)) return "Yesterday";
    return format(date, "MMM d");
  } catch {
    return "";
  }
}
