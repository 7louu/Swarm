"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  featureFlagsApi,
  type FeatureFlag,
  type FeatureFlagKey,
  type FeatureFlagListResponse,
} from "./api";

export const featureFlagKeys = {
  all: ["feature-flags"] as const,
  list: () => [...featureFlagKeys.all, "list"] as const,
};

export function useFeatureFlagsQuery() {
  return useQuery<FeatureFlagListResponse>({
    queryKey: featureFlagKeys.list(),
    queryFn: () => featureFlagsApi.list(),
  });
}

interface ToggleVariables {
  key: FeatureFlagKey;
  enabled: boolean;
}

export function useToggleFeatureFlagMutation() {
  const qc = useQueryClient();
  return useMutation<FeatureFlag, Error, ToggleVariables, { previous?: FeatureFlagListResponse }>({
    mutationFn: ({ key, enabled }) => featureFlagsApi.update(key, enabled),
    onMutate: async ({ key, enabled }) => {
      await qc.cancelQueries({ queryKey: featureFlagKeys.list() });
      const previous = qc.getQueryData<FeatureFlagListResponse>(featureFlagKeys.list());
      if (previous) {
        qc.setQueryData<FeatureFlagListResponse>(featureFlagKeys.list(), {
          flags: previous.flags.map((flag) =>
            flag.key === key ? { ...flag, enabled } : flag,
          ),
        });
      }
      return { previous };
    },
    onError: (_err, _vars, ctx) => {
      if (ctx?.previous) {
        qc.setQueryData(featureFlagKeys.list(), ctx.previous);
      }
    },
    onSettled: () => {
      qc.invalidateQueries({ queryKey: featureFlagKeys.list() });
      // Refresh agent profiles everywhere (home grid, hero, studio cards) so
      // the disabled affordance updates immediately after a toggle.
      qc.invalidateQueries({ queryKey: ["agent-profiles"] });
    },
  });
}
