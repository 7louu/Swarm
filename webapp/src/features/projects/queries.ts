"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import type {
  Project,
  ProjectListResponse,
  Task,
  TaskListResponse,
  UpdateProjectRequest,
  UpdateTaskRequest,
} from "@/types/workspace";
import { projectsApi, tasksApi } from "./api";

export const projectKeys = {
  all: ["projects"] as const,
  list: (qs: string) => [...projectKeys.all, "list", qs] as const,
  detail: (id: string) => [...projectKeys.all, "detail", id] as const,
  tasks: (id: string, qs: string) =>
    [...projectKeys.all, "tasks", id, qs] as const,
};

export const taskKeys = {
  all: ["tasks"] as const,
  detail: (id: string) => [...taskKeys.all, "detail", id] as const,
};

export function useProjectsQuery(qs: string) {
  return useQuery<ProjectListResponse>({
    queryKey: projectKeys.list(qs),
    queryFn: () => projectsApi.list(qs),
  });
}

export function useProjectQuery(id: string | null) {
  return useQuery<Project>({
    queryKey: id ? projectKeys.detail(id) : projectKeys.all,
    queryFn: () => projectsApi.get(id as string),
    enabled: Boolean(id),
  });
}

export function useUpdateProjectMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateProjectRequest) => projectsApi.update(id, body),
    onSuccess: (project) => {
      qc.setQueryData(projectKeys.detail(id), project);
      qc.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useProjectTasksQuery(id: string, qs: string) {
  return useQuery<TaskListResponse>({
    queryKey: projectKeys.tasks(id, qs),
    queryFn: () => projectsApi.tasks(id, qs),
    enabled: Boolean(id),
  });
}

export function useTaskQuery(id: string | null) {
  return useQuery<Task>({
    queryKey: id ? taskKeys.detail(id) : taskKeys.all,
    queryFn: () => tasksApi.get(id as string),
    enabled: Boolean(id),
  });
}

export function useUpdateTaskMutation(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateTaskRequest) => tasksApi.update(id, body),
    onSuccess: (task) => {
      qc.setQueryData(taskKeys.detail(id), task);
      qc.invalidateQueries({ queryKey: taskKeys.all });
      qc.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}
