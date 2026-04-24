import { api } from "@/lib/api";
import type {
  Project,
  ProjectListResponse,
  Task,
  TaskListResponse,
  UpdateProjectRequest,
  UpdateTaskRequest,
} from "@/types/workspace";

export const projectsApi = {
  list: (qs: string) =>
    api.get<ProjectListResponse>(`/api/projects${qs ? `?${qs}` : ""}`),
  get: (id: string) =>
    api.get<Project>(`/api/projects/${encodeURIComponent(id)}`),
  update: (id: string, body: UpdateProjectRequest) =>
    api.patch<Project>(`/api/projects/${encodeURIComponent(id)}`, body),
  tasks: (id: string, qs: string) =>
    api.get<TaskListResponse>(
      `/api/projects/${encodeURIComponent(id)}/tasks${qs ? `?${qs}` : ""}`
    ),
};

export const tasksApi = {
  get: (id: string) => api.get<Task>(`/api/tasks/${encodeURIComponent(id)}`),
  update: (id: string, body: UpdateTaskRequest) =>
    api.patch<Task>(`/api/tasks/${encodeURIComponent(id)}`, body),
};
