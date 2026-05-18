from datetime import datetime, timedelta, timezone
from typing import Optional, Type

from pydantic import BaseModel, Field

from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse

try:
    from swarm.integrations.google_calendar.client import GoogleCalendarClient
except ImportError:
    GoogleCalendarClient = None  # type: ignore[assignment,misc]


class CreateCalendarEventInput(BaseModel):
    summary: str = Field(description="Title of the calendar event.")
    start_datetime: str = Field(
        description="ISO 8601 datetime string for the event start (UTC), e.g. '2026-05-20T09:00:00'."
    )
    duration_minutes: int = Field(default=30, description="Duration of the event in minutes.")
    recurrence: Optional[str] = Field(
        default=None,
        description="Recurrence pattern: 'daily', 'weekdays' (Mon-Fri), or 'weekly'. Omit for a one-off event.",
    )
    attendees: Optional[list[str]] = Field(
        default=None,
        description="Optional list of attendee email addresses.",
    )
    description: Optional[str] = Field(default=None, description="Optional description or agenda for the event.")


class ListCalendarEventsInput(BaseModel):
    time_min: Optional[str] = Field(
        default=None,
        description="ISO 8601 datetime string for the start of the query window (UTC). Defaults to now.",
    )
    time_max: Optional[str] = Field(
        default=None,
        description="ISO 8601 datetime string for the end of the query window (UTC). Defaults to 7 days from now.",
    )
    max_results: int = Field(default=10, description="Maximum number of events to return.")


class CreateCalendarEventTool(SwarmBaseTool):
    name: str = "create_calendar_event"
    description: str = (
        "Create a Google Calendar event for the authenticated user. Supports one-off and recurring events "
        "(daily, weekdays, weekly). Requires a connected Google Calendar account."
    )
    args_schema: Type[BaseModel] = CreateCalendarEventInput
    tags: list = ["external_api", "calendar"]
    google_calendar_client: Optional[object] = None

    async def _arun(
        self,
        summary: str,
        start_datetime: str,
        duration_minutes: int = 30,
        recurrence: Optional[str] = None,
        attendees: Optional[list[str]] = None,
        description: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user
        if self.google_calendar_client is None:
            return self._build_error_response("Google Calendar client not configured.")

        from sqlalchemy import select

        from swarm.database.models.google_calendar_credential import GoogleCalendarCredential

        try:
            result = await self.session.execute(
                select(GoogleCalendarCredential).where(
                    GoogleCalendarCredential.user_id == self.user_id,
                    GoogleCalendarCredential.is_active.is_(True),
                )
            )
            credential = result.scalars().first()
        except Exception as exc:
            return self._build_error_response(f"Failed to load Google Calendar credential: {exc}")

        if credential is None:
            return self._build_error_response(
                "No active Google Calendar connection. Connect Google Calendar in Studio first."
            )

        if credential.token_expires_at and credential.token_expires_at < datetime.now(timezone.utc).replace(
            tzinfo=None
        ):
            refreshed = await self.google_calendar_client.refresh_access_token(credential.refresh_token)
            if refreshed is None:
                return self._build_error_response("Failed to refresh Google Calendar access token.")
            credential.access_token = refreshed["access_token"]
            if "refresh_token" in refreshed:
                credential.refresh_token = refreshed["refresh_token"]
            expires_in = refreshed.get("expires_in", 3600)
            credential.token_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
                seconds=expires_in
            )
            try:
                await self.session.commit()
            except Exception:
                await self.session.rollback()

        try:
            start = datetime.fromisoformat(start_datetime.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            return self._build_error_response(
                f"Invalid start_datetime format: '{start_datetime}'. Use ISO 8601, e.g. '2026-05-20T09:00:00'."
            )

        end = start + timedelta(minutes=duration_minutes)

        event = await self.google_calendar_client.create_event(
            access_token=credential.access_token,
            summary=summary,
            start=start,
            end=end,
            recurrence=recurrence,
            attendees=attendees,
            description=description,
        )

        if event is None:
            return self._build_error_response("Google Calendar API call failed. Check your connection and try again.")

        event_start = event.get("start", {}).get("dateTime") or start.isoformat()
        event_html_link = event.get("htmlLink")

        try:
            from swarm.workers.tasks.notifications import create_calendar_event_notification

            await create_calendar_event_notification(
                self.session,
                user_id=self.user_id,
                summary=summary,
                start=event_start,
                html_link=event_html_link,
            )
        except Exception:
            import logging

            logging.warning("Failed to create calendar_event_created notification")

        return self._build_success_response(
            data={
                "event_id": event.get("id"),
                "summary": event.get("summary"),
                "start": event_start,
                "end": event.get("end", {}).get("dateTime"),
                "recurrence": event.get("recurrence"),
                "html_link": event_html_link,
                "attendees": [a.get("email") for a in event.get("attendees", [])],
            }
        )


class ListCalendarEventsTool(SwarmBaseTool):
    name: str = "list_calendar_events"
    description: str = (
        "List upcoming events from the user's Google Calendar. Requires a connected Google Calendar account."
    )
    args_schema: Type[BaseModel] = ListCalendarEventsInput
    tags: list = ["external_api", "calendar"]
    google_calendar_client: Optional[object] = None

    async def _arun(
        self,
        time_min: Optional[str] = None,
        time_max: Optional[str] = None,
        max_results: int = 10,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user
        if self.google_calendar_client is None:
            return self._build_error_response("Google Calendar client not configured.")

        from sqlalchemy import select

        from swarm.database.models.google_calendar_credential import GoogleCalendarCredential

        try:
            result = await self.session.execute(
                select(GoogleCalendarCredential).where(
                    GoogleCalendarCredential.user_id == self.user_id,
                    GoogleCalendarCredential.is_active.is_(True),
                )
            )
            credential = result.scalars().first()
        except Exception as exc:
            return self._build_error_response(f"Failed to load Google Calendar credential: {exc}")

        if credential is None:
            return self._build_error_response(
                "No active Google Calendar connection. Connect Google Calendar in Studio first."
            )

        if credential.token_expires_at and credential.token_expires_at < datetime.now(timezone.utc).replace(
            tzinfo=None
        ):
            refreshed = await self.google_calendar_client.refresh_access_token(credential.refresh_token)
            if refreshed is None:
                return self._build_error_response("Failed to refresh Google Calendar access token.")
            credential.access_token = refreshed["access_token"]
            if "refresh_token" in refreshed:
                credential.refresh_token = refreshed["refresh_token"]
            expires_in = refreshed.get("expires_in", 3600)
            credential.token_expires_at = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(
                seconds=expires_in
            )
            try:
                await self.session.commit()
            except Exception:
                await self.session.rollback()

        now = datetime.now(timezone.utc).replace(tzinfo=None)

        try:
            t_min = datetime.fromisoformat(time_min.replace("Z", "+00:00")).replace(tzinfo=None) if time_min else now
            t_max = (
                datetime.fromisoformat(time_max.replace("Z", "+00:00")).replace(tzinfo=None)
                if time_max
                else now + timedelta(days=7)
            )
        except ValueError as exc:
            return self._build_error_response(f"Invalid datetime format: {exc}")

        events = await self.google_calendar_client.list_events(
            access_token=credential.access_token,
            time_min=t_min,
            time_max=t_max,
            max_results=max_results,
        )

        if events is None:
            return self._build_error_response("Google Calendar API call failed. Check your connection and try again.")

        formatted = [
            {
                "event_id": e.get("id"),
                "summary": e.get("summary", "(No title)"),
                "start": e.get("start", {}).get("dateTime") or e.get("start", {}).get("date"),
                "end": e.get("end", {}).get("dateTime") or e.get("end", {}).get("date"),
                "html_link": e.get("htmlLink"),
                "attendees": [a.get("email") for a in e.get("attendees", [])],
            }
            for e in events
        ]

        return self._build_success_response(data={"events": formatted, "count": len(formatted)})
