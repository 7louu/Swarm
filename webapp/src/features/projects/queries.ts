"use client";

import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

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
import { projectsApi, tasksApi } from "./api";

export const projectKeys = {
  all: ["projects"] as const,
  list: (qs: string, cloudId?: string) =>
    [...projectKeys.all, "list", qs, cloudId ?? ""] as const,
  detail: (idOrKey: string, cloudId?: string) =>
    [...projectKeys.all, "detail", idOrKey, cloudId ?? ""] as const,
  tasks: (projectKey: string, qs: string, cloudId?: string) =>
    [...projectKeys.all, "tasks", projectKey, qs, cloudId ?? ""] as const,
};

export const taskKeys = {
  all: ["tasks"] as const,
  detail: (idOrKey: string, cloudId?: string) =>
    [...taskKeys.all, "detail", idOrKey, cloudId ?? ""] as const,
};

export function useProjectsQuery(qs: string, cloudId?: string) {
  return useInfiniteQuery<ProjectListResponse>({
    queryKey: projectKeys.list(qs, cloudId),
    queryFn: ({ pageParam }) =>
      projectsApi.list(qs, pageParam as string | undefined, cloudId),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });
}

export function useProjectQuery(idOrKey: string | null, cloudId?: string) {
  return useQuery<Project>({
    queryKey: idOrKey ? projectKeys.detail(idOrKey, cloudId) : projectKeys.all,
    queryFn: () => projectsApi.get(idOrKey as string, cloudId),
    enabled: Boolean(idOrKey),
  });
}

export function useCreateProjectMutation(cloudId?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateProjectRequest) =>
      projectsApi.create(body, cloudId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useUpdateProjectMutation(idOrKey: string, cloudId?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateProjectRequest) =>
      projectsApi.update(idOrKey, body, cloudId),
    onSuccess: (project) => {
      qc.setQueryData(projectKeys.detail(idOrKey, cloudId), project);
      qc.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}

export function useProjectTasksQuery(
  projectKey: string,
  qs: string,
  cloudId?: string
) {
  return useInfiniteQuery<TaskListResponse>({
    queryKey: projectKeys.tasks(projectKey, qs, cloudId),
    queryFn: ({ pageParam }) =>
      projectsApi.tasks(
        projectKey,
        qs,
        pageParam as string | undefined,
        cloudId
      ),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    enabled: Boolean(projectKey),
  });
}

export function useCreateTaskMutation(projectKey: string, cloudId?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CreateTaskRequest) =>
      projectsApi.createTask(projectKey, body, cloudId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: projectKeys.all });
      qc.invalidateQueries({ queryKey: taskKeys.all });
    },
  });
}

export function useTaskQuery(idOrKey: string | null, cloudId?: string) {
  return useQuery<Task>({
    queryKey: idOrKey ? taskKeys.detail(idOrKey, cloudId) : taskKeys.all,
    queryFn: () => tasksApi.get(idOrKey as string, cloudId),
    enabled: Boolean(idOrKey),
  });
}

export function useUpdateTaskMutation(idOrKey: string, cloudId?: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: UpdateTaskRequest) =>
      tasksApi.update(idOrKey, body, cloudId),
    onSuccess: (task) => {
      qc.setQueryData(taskKeys.detail(idOrKey, cloudId), task);
      qc.invalidateQueries({ queryKey: taskKeys.all });
      qc.invalidateQueries({ queryKey: projectKeys.all });
    },
  });
}
