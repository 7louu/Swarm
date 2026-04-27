import { api } from "@/lib/api";

export type TonePreset = "formal" | "casual" | "concise" | "detailed";

export interface AgentPreference {
  agent_name: string;
  tone_preset: TonePreset | null;
  custom_instructions: string | null;
  updated_at: string | null;
}

export interface AgentPreferenceListResponse {
  preferences: AgentPreference[];
}

export interface UpdatePreferenceBody {
  tone_preset?: TonePreset | null;
  custom_instructions?: string | null;
}

export interface UserSkill {
  id: string;
  trigger: string;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export interface SkillListResponse {
  skills: UserSkill[];
  total: number;
}

export interface CreateSkillBody {
  trigger: string;
  title: string;
  content: string;
}

export interface UpdateSkillBody {
  trigger?: string;
  title?: string;
  content?: string;
}

export const studioApi = {
  listPreferences: () =>
    api.get<AgentPreferenceListResponse>("/api/studio/preferences"),

  patchPreference: (agentName: string, body: UpdatePreferenceBody) =>
    api.patch<AgentPreference>(`/api/studio/preferences/${agentName}`, body),

  listSkills: () => api.get<SkillListResponse>("/api/studio/skills"),

  createSkill: (body: CreateSkillBody) =>
    api.post<UserSkill>("/api/studio/skills", body),

  updateSkill: (skillId: string, body: UpdateSkillBody) =>
    api.patch<UserSkill>(`/api/studio/skills/${skillId}`, body),

  deleteSkill: (skillId: string) =>
    api.delete<void>(`/api/studio/skills/${skillId}`),
};
