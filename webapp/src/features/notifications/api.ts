import { api } from "@/lib/api";

export interface NotificationItem {
  id: string;
  type: string;
  payload: Record<string, unknown>;
  read_at: string | null;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

export const notificationsApi = {
  list: (params: { unread_only?: boolean; page?: number; pageSize?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.unread_only) qs.set("unread_only", "true");
    if (params.page) qs.set("page", String(params.page));
    if (params.pageSize) qs.set("page_size", String(params.pageSize));
    const suffix = qs.toString();
    return api.get<NotificationListResponse>(
      `/api/notifications${suffix ? `?${suffix}` : ""}`,
    );
  },
  markRead: (id: string) =>
    api.patch<NotificationItem>(`/api/notifications/${encodeURIComponent(id)}/read`),
  markAllRead: () => api.post<void>(`/api/notifications/read-all`),
};
