import logging
from typing import Any, Optional
from urllib.parse import urlencode

import httpx


class AtlassianAuthError(Exception):
    """Raised when Atlassian rejects the token (401/403) and a refresh is required."""


class AtlassianApiError(Exception):
    """Raised when Atlassian returns a non-auth error (4xx other than 401/403, or 5xx)."""


class JiraTransitionError(Exception):
    """Raised when a requested status transition is not available on the issue."""

    def __init__(self, message: str, available: Optional[list[str]] = None):
        super().__init__(message)
        self.available = available or []


class AtlassianClient:
    AUTH_URL = "https://auth.atlassian.com/authorize"
    TOKEN_URL = "https://auth.atlassian.com/oauth/token"
    ACCESSIBLE_RESOURCES_URL = "https://api.atlassian.com/oauth/token/accessible-resources"
    JIRA_API_BASE = "https://api.atlassian.com/ex/jira"
    AUDIENCE = "api.atlassian.com"
    DEFAULT_SCOPES = (
        "read:jira-work",
        "write:jira-work",
        "read:jira-user",
        "manage:jira-project",
        "offline_access",
    )

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(30.0, connect=5.0),
            headers={"Content-Type": "application/json"},
        )

    def get_auth_url(self, state: str, scopes: Optional[list[str]] = None) -> str:
        params = {
            "audience": self.AUDIENCE,
            "client_id": self.client_id,
            "scope": " ".join(scopes or self.DEFAULT_SCOPES),
            "redirect_uri": self.redirect_uri,
            "state": state,
            "response_type": "code",
            "prompt": "consent",
        }
        return f"{self.AUTH_URL}?{urlencode(params)}"

    async def exchange_code_for_token(self, code: str) -> Optional[dict]:
        try:
            response = await self.http_client.post(
                self.TOKEN_URL,
                json={
                    "grant_type": "authorization_code",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "code": code,
                    "redirect_uri": self.redirect_uri,
                },
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error("Failed to exchange Atlassian code for token: %s", e)
            return None

    async def refresh_access_token(self, refresh_token: str) -> Optional[dict]:
        try:
            response = await self.http_client.post(
                self.TOKEN_URL,
                json={
                    "grant_type": "refresh_token",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": refresh_token,
                },
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error("Failed to refresh Atlassian access token: %s", e)
            return None

    async def get_accessible_resources(self, access_token: str) -> Optional[list[dict]]:
        try:
            response = await self.http_client.get(
                self.ACCESSIBLE_RESOURCES_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error("Failed to fetch Atlassian accessible resources: %s", e)
            return None

    async def _jira_request(
        self,
        method: str,
        cloud_id: str,
        path: str,
        access_token: str,
        *,
        json: Optional[dict] = None,
        params: Optional[dict] = None,
    ) -> Any:
        url = f"{self.JIRA_API_BASE}/{cloud_id}/rest/api/3{path}"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        try:
            response = await self.http_client.request(method, url, headers=headers, json=json, params=params)
        except httpx.RequestError as e:
            raise AtlassianApiError(f"Atlassian request error: {e}") from e

        if response.status_code in (401, 403):
            raise AtlassianAuthError(f"Atlassian auth error {response.status_code}: {response.text}")
        if response.status_code >= 400:
            raise AtlassianApiError(f"Atlassian API error {response.status_code}: {response.text}")
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    async def search_projects(
        self,
        cloud_id: str,
        access_token: str,
        *,
        query: Optional[str] = None,
        start_at: int = 0,
        max_results: int = 50,
    ) -> dict:
        params: dict = {"startAt": start_at, "maxResults": max_results}
        if query:
            params["query"] = query
        return await self._jira_request("GET", cloud_id, "/project/search", access_token, params=params)

    async def get_project(self, cloud_id: str, access_token: str, project_id_or_key: str) -> dict:
        return await self._jira_request(
            "GET",
            cloud_id,
            f"/project/{project_id_or_key}",
            access_token,
        )

    async def create_project(self, cloud_id: str, access_token: str, body: dict) -> dict:
        return await self._jira_request("POST", cloud_id, "/project", access_token, json=body)

    async def update_project(self, cloud_id: str, access_token: str, project_id_or_key: str, body: dict) -> dict:
        return await self._jira_request(
            "PUT",
            cloud_id,
            f"/project/{project_id_or_key}",
            access_token,
            json=body,
        )

    async def search_issues_jql(
        self,
        cloud_id: str,
        access_token: str,
        *,
        jql: str,
        fields: list[str],
        next_page_token: Optional[str] = None,
        max_results: int = 50,
    ) -> dict:
        body: dict = {
            "jql": jql,
            "fields": fields,
            "maxResults": max_results,
        }
        if next_page_token:
            body["nextPageToken"] = next_page_token
        return await self._jira_request("POST", cloud_id, "/search/jql", access_token, json=body)

    async def get_issue(
        self,
        cloud_id: str,
        access_token: str,
        issue_id_or_key: str,
        *,
        fields: Optional[list[str]] = None,
    ) -> dict:
        params: dict = {}
        if fields:
            params["fields"] = ",".join(fields)
        return await self._jira_request(
            "GET",
            cloud_id,
            f"/issue/{issue_id_or_key}",
            access_token,
            params=params or None,
        )

    async def create_issue(self, cloud_id: str, access_token: str, body: dict) -> dict:
        return await self._jira_request("POST", cloud_id, "/issue", access_token, json=body)

    async def update_issue(
        self,
        cloud_id: str,
        access_token: str,
        issue_id_or_key: str,
        body: dict,
    ) -> None:
        await self._jira_request(
            "PUT",
            cloud_id,
            f"/issue/{issue_id_or_key}",
            access_token,
            json=body,
        )

    async def get_transitions(self, cloud_id: str, access_token: str, issue_id_or_key: str) -> dict:
        return await self._jira_request(
            "GET",
            cloud_id,
            f"/issue/{issue_id_or_key}/transitions",
            access_token,
        )

    async def transition_issue(
        self,
        cloud_id: str,
        access_token: str,
        issue_id_or_key: str,
        transition_id: str,
    ) -> None:
        await self._jira_request(
            "POST",
            cloud_id,
            f"/issue/{issue_id_or_key}/transitions",
            access_token,
            json={"transition": {"id": transition_id}},
        )

    async def close(self) -> None:
        await self.http_client.aclose()
