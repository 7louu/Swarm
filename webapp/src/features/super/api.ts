import { api } from "@/lib/api";

export type FeatureFlagKey =
  | "agent_tech_support"
  | "agent_sales"
  | "agent_project_manager"
  | "agent_marketing";

export interface FeatureFlag {
  key: FeatureFlagKey;
  enabled: boolean;
  description: string | null;
  updated_at: string;
}

export interface FeatureFlagListResponse {
  flags: FeatureFlag[];
}

export const featureFlagsApi = {
  list: () => api.get<FeatureFlagListResponse>("/api/admin/feature-flags"),
  update: (key: FeatureFlagKey, enabled: boolean) =>
    api.patch<FeatureFlag>(`/api/admin/feature-flags/${encodeURIComponent(key)}`, {
      enabled,
    }),
};
