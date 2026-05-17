import { api } from "@/lib/api";

export type ScheduleFrequency = "daily" | "weekly";

export interface Trigger {
  id: string;
  user_id: string;
  slug: string;
  label: string;
  action: string;
  payload_template: Record<string, unknown> | null;
  enabled: boolean;
  last_triggered_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TriggerListResponse {
  items: Trigger[];
}

export interface Schedule {
  id: string;
  user_id: string;
  label: string;
  frequency: ScheduleFrequency;
  hour: number;
  day_of_week: number | null;
  action: string;
  payload: Record<string, unknown>;
  enabled: boolean;
  last_run_at: string | null;
  next_run_at: string;
  created_at: string;
  updated_at: string;
}

export interface ScheduleListResponse {
  items: Schedule[];
}

export interface TriggerCreateInput {
  label: string;
  action?: string;
  payload_template?: Record<string, unknown> | null;
}

export interface TriggerUpdateInput {
  label?: string;
  action?: string;
  payload_template?: Record<string, unknown> | null;
  enabled?: boolean;
}

export interface ScheduleCreateInput {
  label: string;
  frequency: ScheduleFrequency;
  hour: number;
  day_of_week?: number | null;
  action?: string;
  payload?: Record<string, unknown>;
}

export interface ScheduleUpdateInput {
  label?: string;
  frequency?: ScheduleFrequency;
  hour?: number;
  day_of_week?: number | null;
  action?: string;
  payload?: Record<string, unknown>;
  enabled?: boolean;
}

export const automationApi = {
  listTriggers: () => api.get<TriggerListResponse>("/api/automation/triggers"),
  createTrigger: (input: TriggerCreateInput) =>
    api.post<Trigger>("/api/automation/triggers", input),
  updateTrigger: (id: string, input: TriggerUpdateInput) =>
    api.patch<Trigger>(`/api/automation/triggers/${encodeURIComponent(id)}`, input),
  deleteTrigger: (id: string) =>
    api.delete<void>(`/api/automation/triggers/${encodeURIComponent(id)}`),

  runTrigger: (id: string) =>
    api.post<{ status: string; run_id: string | null }>(`/api/automation/triggers/${encodeURIComponent(id)}/run`, {}),

  listSchedules: () => api.get<ScheduleListResponse>("/api/automation/schedules"),
  createSchedule: (input: ScheduleCreateInput) =>
    api.post<Schedule>("/api/automation/schedules", input),
  updateSchedule: (id: string, input: ScheduleUpdateInput) =>
    api.patch<Schedule>(`/api/automation/schedules/${encodeURIComponent(id)}`, input),
  deleteSchedule: (id: string) =>
    api.delete<void>(`/api/automation/schedules/${encodeURIComponent(id)}`),
};
