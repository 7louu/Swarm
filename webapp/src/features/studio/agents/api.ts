import { api } from "@/lib/api";

export interface AgentTool {
  name: string;
  description: string;
}

export interface AgentProfile {
  name: string;
  first_name: string;
  role: string;
  accent_hex: string;
  domain: string;
  capabilities: string[];
  example_tasks: string[];
  sample_prompts: string[];
  tools: AgentTool[];
  enabled: boolean;
}

export interface AgentProfileListResponse {
  agents: AgentProfile[];
}

export const agentsApi = {
  listProfiles: () =>
    api.get<AgentProfileListResponse>("/api/agents/profiles"),
};
