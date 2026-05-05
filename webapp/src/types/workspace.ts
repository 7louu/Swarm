// Workspace API types. Mirrors backend Pydantic responses from L16.

export interface OwnerSummary {
  id: string;
  email: string;
  display_name: string | null;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  has_more: boolean;
}

// -- Tickets (HubSpot-backed) --
export type TicketStatus = "open" | "in_progress" | "resolved" | "closed";
export type TicketPriority = "low" | "medium" | "high" | "urgent";

// HubSpot ticket IDs are opaque numeric strings.
export interface Ticket {
  id: string;
  title: string;
  description: string | null;
  status: TicketStatus;
  priority: TicketPriority;
  assigned_to: string | null;
  due_date: string | null;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface TicketListResponse {
  items: Ticket[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface UpdateTicketRequest {
  status?: TicketStatus;
  priority?: TicketPriority;
  notes_to_append?: string;
}

export interface CreateTicketRequest {
  title: string;
  description: string;
  priority?: TicketPriority;
}

export interface IntegrationRequiredError {
  error: "integration_required";
  provider: string;
  message: string;
}

// -- Leads --
export type LeadStatus = "new" | "contacted" | "qualified" | "converted" | "lost";
export type LeadSource = "linkedin" | "website" | "referral" | "event" | "other";

export interface Lead {
  id: string;
  name: string;
  email: string | null;
  company: string | null;
  linkedin_url: string | null;
  phone: string | null;
  status: LeadStatus;
  source: LeadSource;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface LeadListResponse {
  items: Lead[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface CreateLeadRequest {
  name: string;
  email?: string;
  company?: string;
  linkedin_url?: string;
  phone?: string;
  source?: LeadSource;
  notes?: string;
}

export interface UpdateLeadRequest {
  status?: LeadStatus;
  notes_to_append?: string;
}

// -- Projects --
export type ProjectStatus = "active" | "on_hold" | "completed" | "archived";

export interface Project {
  id: string;
  owner_id: string;
  name: string;
  description: string | null;
  status: ProjectStatus;
  created_at: string;
  updated_at: string;
  task_count: number;
  owner: OwnerSummary | null;
}

export type ProjectListResponse = PaginatedResponse<Project>;

export interface UpdateProjectRequest {
  name?: string;
  description?: string;
  status?: ProjectStatus;
}

// -- Tasks --
export type TaskStatus = "todo" | "in_progress" | "done" | "blocked";
export type TaskPriority = "low" | "medium" | "high" | "urgent";

export interface Task {
  id: string;
  owner_id: string;
  project_id: string;
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  assigned_to: string | null;
  due_date: string | null;
  created_at: string;
  updated_at: string;
  owner: OwnerSummary | null;
}

export type TaskListResponse = PaginatedResponse<Task>;

export interface UpdateTaskRequest {
  status?: TaskStatus;
  priority?: TaskPriority;
  assigned_to?: string | null;
  due_date?: string | null;
}

// -- Drafts --
export type ContentStatus =
  | "pending"
  | "draft"
  | "approved"
  | "rejected"
  | "scheduled"
  | "published"
  | "failed";
export type Platform = "linkedin" | "twitter" | "telegram";

export interface ContentDraft {
  id: string;
  event_id: string | null;
  owner_id: string | null;
  platform: Platform;
  content: string;
  status: ContentStatus;
  scheduled_at: string | null;
  published_at: string | null;
  created_at: string;
  updated_at: string;
  owner: OwnerSummary | null;
}

export type ContentDraftListResponse = PaginatedResponse<ContentDraft>;

// -- Events --
export type EventStatus = "active" | "deleted";
export type EventPriority = "low" | "medium" | "high";
export type EventType =
  | "conference"
  | "meetup"
  | "webinar"
  | "product_launch"
  | "other";

export interface EventItem {
  id: string;
  owner_id: string | null;
  title: string;
  description: string | null;
  source_url: string | null;
  type: EventType;
  priority: EventPriority;
  status: EventStatus;
  scheduled_at: string | null;
  created_at: string;
  updated_at: string;
  owner: OwnerSummary | null;
}

export type EventListResponse = PaginatedResponse<EventItem>;

// -- Filters --
export interface WorkspaceFilters {
  q?: string;
  status?: string;
  priority?: string;
  source?: string;
  assigned_to?: string;
  sort?: string;
  order?: "asc" | "desc";
  page?: number;
  page_size?: number;
}
