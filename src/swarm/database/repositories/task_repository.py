from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from enum import Enum
from typing import Literal, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

StatusCategory = Literal["new", "indeterminate", "done", "undefined"]


class TaskPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


@dataclass
class JiraAssignee:
    account_id: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None


@dataclass
class TaskDTO:
    id: str
    key: str
    project_key: str
    title: str
    description: Optional[str]
    status_name: str
    status_category: StatusCategory
    priority: TaskPriority
    cloud_id: str
    assignee: Optional[JiraAssignee] = None
    due_date: Optional[date] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


class JiraNotConnectedError(Exception):
    """Raised when the requesting user has no active Atlassian/Jira credential."""


class JiraTaskRepository:
    def __init__(self, atlassian_client, access_token: str):
        self._client = atlassian_client
        self._token = access_token

    async def list_for_project(
        self,
        cloud_id: str,
        project_key: str,
        *,
        status: Optional[str] = None,
        priority: Optional[TaskPriority] = None,
        assignee_account_id: Optional[str] = None,
        text_query: Optional[str] = None,
        next_page_token: Optional[str] = None,
        limit: int = 50,
    ) -> tuple[list[TaskDTO], Optional[str]]:
        from swarm.integrations.atlassian.mappers import (
            ISSUE_FIELDS,
            PRIORITY_TO_JIRA,
            issue_to_dto,
        )

        clauses = [f'project = "{project_key}"']
        if status:
            # Jira status names can contain spaces; quote them.
            clauses.append(f'status = "{status}"')
        if priority is not None:
            clauses.append(f'priority = "{PRIORITY_TO_JIRA[priority]}"')
        if assignee_account_id:
            clauses.append(f'assignee = "{assignee_account_id}"')
        if text_query:
            escaped = text_query.replace('"', '\\"')
            clauses.append(f'text ~ "{escaped}"')
        clauses.append('issuetype = "Task"')
        jql = " AND ".join(clauses) + " ORDER BY created DESC"

        payload = await self._client.search_issues_jql(
            cloud_id,
            self._token,
            jql=jql,
            fields=ISSUE_FIELDS,
            next_page_token=next_page_token,
            max_results=limit,
        )
        issues = payload.get("issues", []) or []
        results = [issue_to_dto(item, cloud_id) for item in issues]
        next_token = payload.get("nextPageToken")
        return results, next_token

    async def get(self, cloud_id: str, issue_id_or_key: str) -> Optional[TaskDTO]:
        from swarm.integrations.atlassian.client import AtlassianApiError
        from swarm.integrations.atlassian.mappers import ISSUE_FIELDS, issue_to_dto

        try:
            payload = await self._client.get_issue(cloud_id, self._token, issue_id_or_key, fields=ISSUE_FIELDS)
        except AtlassianApiError as exc:
            if "404" in str(exc):
                return None
            raise
        return issue_to_dto(payload, cloud_id)

    async def create(
        self,
        cloud_id: str,
        *,
        project_key: str,
        title: str,
        description: str,
        priority: TaskPriority,
        assignee_account_id: Optional[str] = None,
        due_date: Optional[date] = None,
    ) -> TaskDTO:
        from swarm.integrations.atlassian.mappers import (
            ISSUE_FIELDS,
            build_create_issue_body,
            issue_to_dto,
        )

        body = build_create_issue_body(
            project_key=project_key,
            title=title,
            description=description,
            priority=priority,
            assignee_account_id=assignee_account_id,
            due_date=due_date,
        )
        created = await self._client.create_issue(cloud_id, self._token, body)
        full = await self._client.get_issue(cloud_id, self._token, str(created["key"]), fields=ISSUE_FIELDS)
        return issue_to_dto(full, cloud_id)

    async def update(
        self,
        cloud_id: str,
        issue_id_or_key: str,
        *,
        title: Optional[str] = None,
        description: Optional[str] = None,
        priority: Optional[TaskPriority] = None,
        assignee_account_id: Optional[str] = None,
        due_date: Optional[date] = None,
        append_note: Optional[str] = None,
    ) -> Optional[TaskDTO]:
        from swarm.integrations.atlassian.mappers import (
            ISSUE_FIELDS,
            build_update_issue_body,
            issue_to_dto,
        )

        existing = await self.get(cloud_id, issue_id_or_key)
        if existing is None:
            return None

        new_description = description
        if append_note:
            existing_text = existing.description or ""
            separator = "\n\n" if existing_text else ""
            new_description = f"{existing_text}{separator}[NOTE] {append_note}"

        body = build_update_issue_body(
            title=title,
            description=new_description,
            priority=priority,
            assignee_account_id=assignee_account_id,
            due_date=due_date,
        )
        if body.get("fields"):
            await self._client.update_issue(cloud_id, self._token, issue_id_or_key, body)

        full = await self._client.get_issue(cloud_id, self._token, issue_id_or_key, fields=ISSUE_FIELDS)
        return issue_to_dto(full, cloud_id)

    async def transition(self, cloud_id: str, issue_id_or_key: str, *, target_status_name: str) -> Optional[TaskDTO]:
        from swarm.integrations.atlassian.client import JiraTransitionError
        from swarm.integrations.atlassian.mappers import ISSUE_FIELDS, issue_to_dto

        existing = await self.get(cloud_id, issue_id_or_key)
        if existing is None:
            return None

        payload = await self._client.get_transitions(cloud_id, self._token, issue_id_or_key)
        transitions = payload.get("transitions", []) or []
        wanted = target_status_name.strip().lower()
        match = None
        for t in transitions:
            to_status = ((t.get("to") or {}).get("name") or "").lower()
            t_name = (t.get("name") or "").lower()
            if to_status == wanted or t_name == wanted:
                match = t
                break
        if match is None:
            raise JiraTransitionError(
                (f"Status '{target_status_name}' is not a valid transition for this issue."),
                available=[(t.get("to") or {}).get("name") for t in transitions if t.get("to")],
            )
        await self._client.transition_issue(cloud_id, self._token, issue_id_or_key, str(match["id"]))
        full = await self._client.get_issue(cloud_id, self._token, issue_id_or_key, fields=ISSUE_FIELDS)
        return issue_to_dto(full, cloud_id)


# Refresh the Atlassian access token when it is within this window of expiry.
_ATLASSIAN_REFRESH_BUFFER = timedelta(minutes=5)


async def _ensure_valid_atlassian_token(
    credential,
    atlassian_client,
    session: AsyncSession,
) -> str:
    """Return a valid Atlassian access token, refreshing proactively if needed.

    Raises JiraNotConnectedError when refresh is impossible (no refresh token
    stored, or Atlassian rejects the refresh request).
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if credential.token_expires_at > now + _ATLASSIAN_REFRESH_BUFFER:
        return credential.access_token

    if not credential.refresh_token:
        raise JiraNotConnectedError("Atlassian access token is expired and no refresh token is available.")

    token_data = await atlassian_client.refresh_access_token(credential.refresh_token)
    if not token_data:
        raise JiraNotConnectedError("Failed to refresh Atlassian access token — please reconnect.")

    credential.access_token = token_data["access_token"]
    if "refresh_token" in token_data:
        credential.refresh_token = token_data["refresh_token"]
    credential.token_expires_at = now + timedelta(seconds=token_data.get("expires_in", 3600))
    await session.commit()
    return credential.access_token


async def make_task_repository(
    user_id: UUID,
    session: AsyncSession,
    atlassian_client,
) -> "tuple[JiraTaskRepository, list[dict]]":
    if atlassian_client is None:
        raise JiraNotConnectedError("Atlassian integration is not configured on this server.")

    from swarm.database.models.jira_credential import JiraCredential

    result = await session.execute(
        select(JiraCredential).where(
            JiraCredential.user_id == user_id,
            JiraCredential.is_active.is_(True),
        )
    )
    credential = result.scalars().first()
    if credential is None:
        raise JiraNotConnectedError("User has not connected an Atlassian account.")

    access_token = await _ensure_valid_atlassian_token(credential, atlassian_client, session)
    sites = list(credential.accessible_sites or [])
    return JiraTaskRepository(atlassian_client, access_token), sites
