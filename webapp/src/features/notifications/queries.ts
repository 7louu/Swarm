"use client";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { notificationsApi, type NotificationListResponse } from "./api";

export const notificationKeys = {
  all: ["notifications"] as const,
  list: (unreadOnly: boolean, page: number) =>
    [...notificationKeys.all, "list", unreadOnly, page] as const,
};

export function useNotificationsQuery(params: {
  unreadOnly?: boolean;
  page?: number;
  refetchInterval?: number;
} = {}) {
  const unreadOnly = params.unreadOnly ?? false;
  const page = params.page ?? 1;
  return useQuery<NotificationListResponse>({
    queryKey: notificationKeys.list(unreadOnly, page),
    queryFn: () =>
      notificationsApi.list({ unread_only: unreadOnly, page, pageSize: 20 }),
    refetchInterval: params.refetchInterval ?? 30_000,
  });
}

export function useMarkNotificationReadMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => notificationsApi.markRead(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}

export function useMarkAllNotificationsReadMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => notificationsApi.markAllRead(),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: notificationKeys.all });
    },
  });
}
