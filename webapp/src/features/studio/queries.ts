"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  studioApi,
  type AgentPreferenceListResponse,
  type CreateSkillBody,
  type SkillListResponse,
  type UpdatePreferenceBody,
  type UpdateSkillBody,
} from "./api";

// ---------------------------------------------------------------------------
// Query keys
// ---------------------------------------------------------------------------

export const studioKeys = {
  preferences: ["studio", "preferences"] as const,
  skills: ["studio", "skills"] as const,
};

// ---------------------------------------------------------------------------
// Preferences
// ---------------------------------------------------------------------------

export function usePreferencesQuery() {
  return useQuery<AgentPreferenceListResponse>({
    queryKey: studioKeys.preferences,
    queryFn: () => studioApi.listPreferences(),
    staleTime: 2 * 60 * 1000,
  });
}

export function usePatchPreferenceMutation(agentName: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdatePreferenceBody) =>
      studioApi.patchPreference(agentName, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: studioKeys.preferences });
    },
  });
}

// ---------------------------------------------------------------------------
// Skills
// ---------------------------------------------------------------------------

export function useSkillsQuery() {
  return useQuery<SkillListResponse>({
    queryKey: studioKeys.skills,
    queryFn: () => studioApi.listSkills(),
    staleTime: 60 * 1000,
  });
}

export function useCreateSkillMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateSkillBody) => studioApi.createSkill(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: studioKeys.skills });
    },
  });
}

export function useUpdateSkillMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: UpdateSkillBody }) =>
      studioApi.updateSkill(id, body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: studioKeys.skills });
    },
  });
}

export function useDeleteSkillMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (skillId: string) => studioApi.deleteSkill(skillId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: studioKeys.skills });
    },
  });
}
