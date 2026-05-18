import logging
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode

import httpx

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_CALENDAR_API = "https://www.googleapis.com/calendar/v3"

SCOPES = "openid email https://www.googleapis.com/auth/calendar.events"

_RECURRENCE_MAP = {
    "daily": "RRULE:FREQ=DAILY",
    "weekdays": "RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR",
    "weekly": "RRULE:FREQ=WEEKLY",
}


class GoogleCalendarClient:
    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri
        self.http_client = httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=5.0))

    def get_auth_url(self, state: str) -> str:
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": SCOPES,
            "state": state,
            "access_type": "offline",
            "prompt": "consent",
        }
        return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"

    async def exchange_code_for_token(self, code: str) -> dict | None:
        try:
            response = await self.http_client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": self.redirect_uri,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            logging.error("Failed to exchange Google Calendar code for token: %s", exc)
            return None

    async def refresh_access_token(self, refresh_token: str) -> dict | None:
        try:
            response = await self.http_client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            logging.error("Failed to refresh Google Calendar access token: %s", exc)
            return None

    async def create_event(
        self,
        access_token: str,
        summary: str,
        start: datetime,
        end: datetime,
        recurrence: Optional[str] = None,
        attendees: Optional[list[str]] = None,
        description: Optional[str] = None,
    ) -> dict | None:
        body: dict = {
            "summary": summary,
            "start": {"dateTime": start.replace(tzinfo=timezone.utc).isoformat(), "timeZone": "UTC"},
            "end": {"dateTime": end.replace(tzinfo=timezone.utc).isoformat(), "timeZone": "UTC"},
        }
        if recurrence and recurrence in _RECURRENCE_MAP:
            body["recurrence"] = [_RECURRENCE_MAP[recurrence]]
        if attendees:
            body["attendees"] = [{"email": email} for email in attendees]
        if description:
            body["description"] = description
        try:
            response = await self.http_client.post(
                f"{GOOGLE_CALENDAR_API}/calendars/primary/events",
                json=body,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            logging.error("Failed to create Google Calendar event: %s", exc)
            return None

    async def list_events(
        self,
        access_token: str,
        time_min: datetime,
        time_max: datetime,
        max_results: int = 10,
    ) -> list[dict] | None:
        params = {
            "timeMin": time_min.replace(tzinfo=timezone.utc).isoformat(),
            "timeMax": time_max.replace(tzinfo=timezone.utc).isoformat(),
            "maxResults": max_results,
            "singleEvents": "true",
            "orderBy": "startTime",
        }
        try:
            response = await self.http_client.get(
                f"{GOOGLE_CALENDAR_API}/calendars/primary/events",
                params=params,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            return response.json().get("items", [])
        except (httpx.HTTPStatusError, httpx.RequestError) as exc:
            logging.error("Failed to list Google Calendar events: %s", exc)
            return None

    async def close(self) -> None:
        await self.http_client.aclose()
