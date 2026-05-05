import { api } from "@/lib/api";
import type {
  CreateProjectRequest,
  CreateTaskRequest,
  Project,
  ProjectListResponse,
  Task,
  TaskListResponse,
  UpdateProjectRequest,
  UpdateTaskRequest,
} from "@/types/workspace";

function buildQs(qs: string, after?: string, cloudId?: string): string {
  const params = new URLSearchParams(qs);
  // Jira REST uses cursor-based pagination.
  params.delete("page");
  params.delete("page_size");
  if (after) params.set("after", after);
  if (cloudId) params.set("cloud_id", cloudId);
  const out = params.toString();
  return out ? `?${out}` : "";
}

function cloudQs(cloudId?: string): string {
  return cloudId ? `?cloud_id=${encodeURIComponent(cloudId)}` : "";
}

export const projectsApi = {
  list: (qs: string, after?: string, cloudId?: string) =>
    api.get<ProjectListResponse>(`/api/projects${buildQs(qs, after, cloudId)}`),
  get: (idOrKey: string, cloudId?: string) =>
    api.get<Project>(
      `/api/projects/${encodeURIComponent(idOrKey)}${cloudQs(cloudId)}`
    ),
  create: (body: CreateProjectRequest, cloudId?: string) =>
    api.post<Project>(`/api/projects${cloudQs(cloudId)}`, body),
  update: (idOrKey: string, body: UpdateProjectRequest, cloudId?: string) =>
    api.patch<Project>(
      `/api/projects/${encodeURIComponent(idOrKey)}${cloudQs(cloudId)}`,
      body
    ),
  tasks: (projectKey: string, qs: string, after?: string, cloudId?: string) =>
    api.get<TaskListResponse>(
      `/api/projects/${encodeURIComponent(projectKey)}/tasks${buildQs(qs, after, cloudId)}`
    ),
  createTask: (projectKey: string, body: CreateTaskRequest, cloudId?: string) =>
    api.post<Task>(
      `/api/projects/${encodeURIComponent(projectKey)}/tasks${cloudQs(cloudId)}`,
      body
    ),
};

export const tasksApi = {
  get: (idOrKey: string, cloudId?: string) =>
    api.get<Task>(`/api/tasks/${encodeURIComponent(idOrKey)}${cloudQs(cloudId)}`),
  update: (idOrKey: string, body: UpdateTaskRequest, cloudId?: string) =>
    api.patch<Task>(
      `/api/tasks/${encodeURIComponent(idOrKey)}${cloudQs(cloudId)}`,
      body
    ),
};
