export type UserRole = "user" | "admin" | "super_admin";

export type PrimaryUseCase =
  | "support"
  | "sales"
  | "project_management"
  | "marketing"
  | "all";

export type AuthProvider = "local" | "google";

export interface User {
  id: string;
  email: string;
  display_name: string | null;
  role: UserRole;
  is_active: boolean;
  avatar_seed: string;
  avatar_style: string;
  primary_use_case: PrimaryUseCase | null;
  onboarding_completed: boolean;
  onboarding_version: number;
  auth_provider: AuthProvider;
  google_linked: boolean;
  email_verified: boolean;
  created_at: string;
  updated_at: string;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  display_name?: string;
  role?: UserRole;
}

export interface UpdateProfileRequest {
  display_name?: string;
  password?: string;
}

export type MessageType = "user" | "assistant";

export type AgentName =
  | "tech_support"
  | "sales"
  | "project_manager"
  | "marketing";

export interface ChatMessageRequest {
  session_id: string;
  message: string;
}

export interface ChatMessageResponse {
  agent_name: string;
  content: string;
  session_id: string;
  timestamp: string;
  transfer_occurred: boolean;
  session_title?: string | null;
  disabled_agent?: string | null;
}

export interface ToolCallEntry {
  call_id: string;
  tool_name: string;
  display_label: string;
  agent: string;
  status: "pending" | "done" | "failed";
}

export interface TrailEntry {
  hop: number;
  from: AgentName | null;
  to: AgentName | "FINISH";
  reason: string;
  ts?: string;
}

export interface ChatSession {
  session_id: string;
  created_at: string;
  title?: string | null;
}

export interface ChatSessionListResponse {
  sessions: ChatSession[];
}

export interface ChatHistoryMessage {
  type: string;
  content: string;
  timestamp: string | null;
  agent_name: string | null;
  disabled_agent?: string | null;
  trail?: TrailEntry[] | null;
  // Client-only fields for optimistic messages. The backend never sends these.
  _client_id?: string;
  _status?: "sending" | "sent" | "failed" | "cancelled";
  _error_code?: string;
  _error_message?: string;
  // Provisional assistant bubble streamed token-by-token. While set, the
  // `content` field is empty and `_streaming_content` accumulates tokens.
  _provisional?: boolean;
  _streaming_content?: string;
  tool_calls?: ToolCallEntry[];
}

export interface ChatErrorEnvelope {
  ok: false;
  error: {
    code: string;
    message: string;
    retriable: boolean;
  };
}

export interface ChatHistoryResponse {
  session_id: string;
  messages: ChatHistoryMessage[];
  current_agent: string | null;
  pending_interrupt?: PendingInterrupt | null;
}

export interface PendingInterrupt {
  question: string;
  hop?: number | null;
}

export interface ApiError {
  detail: string;
}
