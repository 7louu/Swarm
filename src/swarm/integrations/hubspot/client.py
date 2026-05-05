import logging
from typing import Any, Optional
from urllib.parse import urlencode

import httpx


class HubspotAuthError(Exception):
    """Raised when HubSpot rejects the token (401/403) and a refresh is required."""


class HubspotApiError(Exception):
    """Raised when HubSpot returns a non-auth error (4xx other than 401/403, or 5xx)."""


class HubspotClient:
    AUTH_URL = "https://app.hubspot.com/oauth/authorize"
    TOKEN_URL = "https://api.hubapi.com/oauth/v1/token"
    API_BASE = "https://api.hubapi.com"
    DEFAULT_SCOPES = ("oauth", "tickets", "crm.objects.contacts.read", "crm.objects.contacts.write")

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
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(scopes or self.DEFAULT_SCOPES),
            "state": state,
        }
        return f"{self.AUTH_URL}?{urlencode(params)}"

    async def exchange_code_for_token(self, code: str) -> Optional[dict]:
        try:
            response = await self.http_client.post(
                self.TOKEN_URL,
                data={
                    "grant_type": "authorization_code",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "code": code,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error("Failed to exchange HubSpot code for token: %s", e)
            return None

    async def refresh_access_token(self, refresh_token: str) -> Optional[dict]:
        try:
            response = await self.http_client.post(
                self.TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": refresh_token,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error("Failed to refresh HubSpot access token: %s", e)
            return None

    async def get_token_info(self, access_token: str) -> Optional[dict]:
        try:
            response = await self.http_client.get(
                f"{self.API_BASE}/oauth/v1/access-tokens/{access_token}",
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as e:
            logging.error("Failed to fetch HubSpot token info: %s", e)
            return None

    async def _request(
        self,
        method: str,
        path: str,
        access_token: str,
        *,
        json: Optional[dict] = None,
        params: Optional[dict] = None,
    ) -> Any:
        url = f"{self.API_BASE}{path}"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        try:
            response = await self.http_client.request(method, url, headers=headers, json=json, params=params)
        except httpx.RequestError as e:
            raise HubspotApiError(f"HubSpot request error: {e}") from e

        if response.status_code in (401, 403):
            raise HubspotAuthError(f"HubSpot auth error {response.status_code}: {response.text}")
        if response.status_code >= 400:
            raise HubspotApiError(f"HubSpot API error {response.status_code}: {response.text}")
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    async def create_ticket(self, access_token: str, properties: dict) -> dict:
        return await self._request("POST", "/crm/v3/objects/tickets", access_token, json={"properties": properties})

    async def get_ticket(self, access_token: str, ticket_id: str, properties: list[str]) -> dict:
        return await self._request(
            "GET",
            f"/crm/v3/objects/tickets/{ticket_id}",
            access_token,
            params={"properties": ",".join(properties)},
        )

    async def update_ticket(self, access_token: str, ticket_id: str, properties: dict) -> dict:
        return await self._request(
            "PATCH",
            f"/crm/v3/objects/tickets/{ticket_id}",
            access_token,
            json={"properties": properties},
        )

    async def list_tickets(
        self,
        access_token: str,
        *,
        properties: list[str],
        limit: int = 20,
        after: Optional[str] = None,
    ) -> dict:
        params: dict = {"limit": limit, "properties": ",".join(properties)}
        if after:
            params["after"] = after
        return await self._request("GET", "/crm/v3/objects/tickets", access_token, params=params)

    async def search_tickets(
        self,
        access_token: str,
        *,
        filter_groups: list[dict],
        properties: list[str],
        limit: int = 20,
        after: Optional[str] = None,
    ) -> dict:
        body: dict = {
            "filterGroups": filter_groups,
            "properties": properties,
            "limit": limit,
            "sorts": [{"propertyName": "createdate", "direction": "DESCENDING"}],
        }
        if after:
            body["after"] = after
        return await self._request("POST", "/crm/v3/objects/tickets/search", access_token, json=body)

    # ----- Contacts (Leads) -----

    async def create_contact(self, access_token: str, properties: dict) -> dict:
        return await self._request("POST", "/crm/v3/objects/contacts", access_token, json={"properties": properties})

    async def get_contact(self, access_token: str, contact_id: str, properties: list[str]) -> dict:
        return await self._request(
            "GET",
            f"/crm/v3/objects/contacts/{contact_id}",
            access_token,
            params={"properties": ",".join(properties)},
        )

    async def update_contact(self, access_token: str, contact_id: str, properties: dict) -> dict:
        return await self._request(
            "PATCH",
            f"/crm/v3/objects/contacts/{contact_id}",
            access_token,
            json={"properties": properties},
        )

    async def list_contacts(
        self,
        access_token: str,
        *,
        properties: list[str],
        limit: int = 20,
        after: Optional[str] = None,
    ) -> dict:
        params: dict = {"limit": limit, "properties": ",".join(properties)}
        if after:
            params["after"] = after
        return await self._request("GET", "/crm/v3/objects/contacts", access_token, params=params)

    async def search_contacts(
        self,
        access_token: str,
        *,
        filter_groups: list[dict],
        properties: list[str],
        limit: int = 20,
        after: Optional[str] = None,
    ) -> dict:
        body: dict = {
            "filterGroups": filter_groups,
            "properties": properties,
            "limit": limit,
            "sorts": [{"propertyName": "createdate", "direction": "DESCENDING"}],
        }
        if after:
            body["after"] = after
        return await self._request("POST", "/crm/v3/objects/contacts/search", access_token, json=body)

    async def close(self) -> None:
        await self.http_client.aclose()
