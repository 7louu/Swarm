"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  automationApi,
  type Schedule,
  type ScheduleCreateInput,
  type ScheduleListResponse,
  type ScheduleUpdateInput,
  type Trigger,
  type TriggerCreateInput,
  type TriggerListResponse,
  type TriggerUpdateInput,
} from "./api";

export interface TriggerRunResponse {
  status: string;
  run_id: string | null;
}

export const triggerKeys = {
  all: ["automation", "triggers"] as const,
};

export const scheduleKeys = {
  all: ["automation", "schedules"] as const,
};

export function useTriggersQuery() {
  return useQuery<TriggerListResponse>({
    queryKey: triggerKeys.all,
    queryFn: () => automationApi.listTriggers(),
  });
}

export function useCreateTriggerMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: TriggerCreateInput) => automationApi.createTrigger(input),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: triggerKeys.all });
    },
  });
}

export function useUpdateTriggerMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: TriggerUpdateInput }) =>
      automationApi.updateTrigger(id, input),
    onSuccess: (data: Trigger) => {
      qc.invalidateQueries({ queryKey: triggerKeys.all });
      return data;
    },
  });
}

export function useRunTriggerMutation() {
  const qc = useQueryClient();
  return useMutation<TriggerRunResponse, Error, string>({
    mutationFn: (id: string) => automationApi.runTrigger(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: triggerKeys.all });
    },
  });
}

export function useDeleteTriggerMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => automationApi.deleteTrigger(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: triggerKeys.all });
    },
  });
}

export function useSchedulesQuery() {
  return useQuery<ScheduleListResponse>({
    queryKey: scheduleKeys.all,
    queryFn: () => automationApi.listSchedules(),
  });
}

export function useCreateScheduleMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (input: ScheduleCreateInput) => automationApi.createSchedule(input),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: scheduleKeys.all });
    },
  });
}

export function useUpdateScheduleMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, input }: { id: string; input: ScheduleUpdateInput }) =>
      automationApi.updateSchedule(id, input),
    onSuccess: (data: Schedule) => {
      qc.invalidateQueries({ queryKey: scheduleKeys.all });
      return data;
    },
  });
}

export function useDeleteScheduleMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => automationApi.deleteSchedule(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: scheduleKeys.all });
    },
  });
}
