import type { AuthProvider, UserRole } from "@/types";

export interface AdminUser {
  id: string;
  email: string;
  display_name: string | null;
  role: UserRole;
  is_active: boolean;
  email_verified: boolean;
  auth_provider: AuthProvider;
  avatar_seed: string;
  avatar_style: string;
  last_seen_at: string | null;
  created_at: string;
  deleted_at: string | null;
}

export interface AdminUsersListResponse {
  items: AdminUser[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

export interface AdminUserUpdateRequest {
  role?: UserRole;
  is_active?: boolean;
}

export type AnalyticsWindow = "7d" | "30d";

export interface AnalyticsOverview {
  users_total: number;
  users_active_7d: number;
  messages_7d: number;
  tool_calls_7d: number;
  open_tickets: number;
  pending_drafts: number;
}

export interface MessagesSeriesPoint {
  day: string;
  agent: string;
  count: number;
}

export interface MessagesSeriesResponse {
  window: AnalyticsWindow;
  agents: string[];
  points: MessagesSeriesPoint[];
}

export interface ToolUsageRow {
  tool_name: string;
  total: number;
  success: number;
  failure: number;
  success_rate: number;
  avg_latency_ms: number;
}

export interface ToolsAnalyticsResponse {
  window: AnalyticsWindow;
  tools: ToolUsageRow[];
}

export interface StatusBreakdownItem {
  status: string;
  count: number;
}

export interface StatusBreakdown {
  entity: string;
  items: StatusBreakdownItem[];
}

export interface ArtifactsAnalyticsResponse {
  breakdowns: StatusBreakdown[];
}

export interface AuditLogActor {
  id: string;
  email: string;
  display_name: string | null;
  role: UserRole;
}

export interface AuditLogEntry {
  id: string;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
  actor: AuditLogActor | null;
}

export interface AuditLogListResponse {
  items: AuditLogEntry[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

export interface AuditActionsResponse {
  actions: string[];
}
