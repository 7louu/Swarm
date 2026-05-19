import type { AgentName, PrimaryUseCase } from "@/types";

export const SELECTION_STORAGE_KEY = "swarm_onboarding_use_cases";

type SpecificUseCase = Exclude<PrimaryUseCase, "all">;

const USE_CASE_TO_AGENT: Record<SpecificUseCase, AgentName> = {
  support: "tech_support",
  sales: "sales",
  project_management: "project_manager",
  marketing: "marketing",
};

export const HUB_AGENTS: AgentName[] = [
  "tech_support",
  "sales",
  "project_manager",
  "marketing",
];

function readStoredUseCases(): SpecificUseCase[] | null {
  if (typeof window === "undefined") return null;
  const raw = window.sessionStorage.getItem(SELECTION_STORAGE_KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as SpecificUseCase[];
    if (!Array.isArray(parsed) || parsed.length === 0) return null;
    return parsed;
  } catch {
    return null;
  }
}


export function deriveSelectedAgents(
  primaryUseCase: PrimaryUseCase | null | undefined
): Set<AgentName> {
  const stored = readStoredUseCases();
  if (stored && stored.length > 0) {
    if (stored.length >= HUB_AGENTS.length) return new Set();
    return new Set(stored.map((uc) => USE_CASE_TO_AGENT[uc]));
  }
  if (!primaryUseCase || primaryUseCase === "all") return new Set();
  const mapped = USE_CASE_TO_AGENT[primaryUseCase as SpecificUseCase];
  return mapped ? new Set([mapped]) : new Set();
}
