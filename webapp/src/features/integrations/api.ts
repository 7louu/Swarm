import { api } from "@/lib/api";
import type {
  IntegrationAuthType,
  IntegrationCategory,
  IntegrationStatus,
} from "./lib/providers";

export interface IntegrationConnection {
  connected: boolean;
  account_name?: string | null;
  connected_at?: string | null;
}

export interface Integration {
  id: string;
  name: string;
  category: IntegrationCategory;
  status: IntegrationStatus;
  auth_type: IntegrationAuthType;
  description: string;
  logo_slug: string;
  scopes: string[];
  docs_url?: string | null;
  connection: IntegrationConnection;
}

export interface IntegrationListResponse {
  integrations: Integration[];
}

export interface IntegrationAuthUrlResponse {
  auth_url: string;
}

export const integrationsApi = {
  list: () => api.get<IntegrationListResponse>("/api/integrations"),
  get: (id: string) =>
    api.get<Integration>(`/api/integrations/${encodeURIComponent(id)}`),
  disconnect: (id: string) =>
    api.delete<void>(`/api/integrations/${encodeURIComponent(id)}`),
  startLinkedinAuth: (returnTo: string) =>
    api.get<IntegrationAuthUrlResponse>(
      `/api/linkedin/auth?return_to=${encodeURIComponent(returnTo)}`
    ),
  startHubspotAuth: (returnTo: string) =>
    api.get<IntegrationAuthUrlResponse>(
      `/api/hubspot/auth?return_to=${encodeURIComponent(returnTo)}`
    ),
  startAtlassianAuth: (returnTo: string) =>
    api.get<IntegrationAuthUrlResponse>(
      `/api/atlassian/auth?return_to=${encodeURIComponent(returnTo)}`
    ),
  startGoogleCalendarAuth: (returnTo: string) =>
    api.get<IntegrationAuthUrlResponse>(
      `/api/google-calendar/auth?return_to=${encodeURIComponent(returnTo)}`
    ),
};
