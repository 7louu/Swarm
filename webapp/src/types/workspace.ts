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

// -- Projects (Jira-backed) --
export interface JiraLead {
  account_id: string;
  display_name: string | null;
  avatar_url: string | null;
}

export interface Project {
  id: string;
  key: string;
  name: string;
  description: string | null;
  cloud_id: string;
  lead: JiraLead | null;
  project_type_key: string | null;
  issue_count: number | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ProjectListResponse {
  items: Project[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface CreateProjectRequest {
  key: string;
  name: string;
  lead_account_id: string;
  description?: string;
  project_type_key?: string;
  project_template_key?: string;
}

export interface UpdateProjectRequest {
  name?: string;
  description?: string;
  lead_account_id?: string;
}

// -- Tasks (Jira-backed) --
export type TaskPriority = "low" | "medium" | "high" | "urgent";
export type TaskStatusCategory = "new" | "indeterminate" | "done" | "undefined";

export interface JiraAssignee {
  account_id: string;
  display_name: string | null;
  avatar_url: string | null;
}

export interface Task {
  id: string;
  key: string;
  project_key: string;
  cloud_id: string;
  title: string;
  description: string | null;
  status_name: string;
  status_category: TaskStatusCategory;
  priority: TaskPriority;
  assignee: JiraAssignee | null;
  due_date: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface TaskListResponse {
  items: Task[];
  next_cursor: string | null;
  has_more: boolean;
}

export interface CreateTaskRequest {
  title: string;
  description?: string;
  priority?: TaskPriority;
  assignee_account_id?: string;
  due_date?: string;
}

export interface UpdateTaskRequest {
  title?: string;
  description?: string;
  priority?: TaskPriority;
  assignee_account_id?: string | null;
  due_date?: string | null;
  status_name?: string;
  notes_to_append?: string;
}

// -- Drafts --
export type ContentStatus =
  | "draft"
  | "pending_approval"
  | "approved"
  | "in_progress"
  | "rejected"
  | "posted"
  | "failed";
export type Platform = "linkedin" | "twitter" | "facebook" | "instagram" | "reddit";

export interface ContentDraft {
  id: string;
  event_id: string | null;
  owner_id: string | null;
  platform: Platform;
  content: string;
  status: ContentStatus;
  rejection_reason: string | null;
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
