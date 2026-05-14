import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.jira_credential import JiraCredential
from swarm.database.repositories.task_repository import (
    JiraNotConnectedError,
    _ensure_valid_atlassian_token,
)
from swarm.integrations.atlassian.client import AtlassianApiError


@dataclass
class JiraLead:
    account_id: str
    display_name: Optional[str] = None
    avatar_url: Optional[str] = None


@dataclass
class ProjectDTO:
    id: str
    key: str
    name: str
    description: Optional[str]
    cloud_id: str
    lead: Optional[JiraLead] = None
    project_type_key: Optional[str] = None
    issue_count: Optional[int] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc).replace(tzinfo=None))


def _encode_cursor(start_at: int) -> str:
    return base64.urlsafe_b64encode(str(start_at).encode("ascii")).decode("ascii")


def _decode_cursor(cursor: Optional[str]) -> int:
    if not cursor:
        return 0
    try:
        return int(base64.urlsafe_b64decode(cursor.encode("ascii")).decode("ascii"))
    except Exception:
        return 0


class JiraProjectRepository:
    def __init__(self, atlassian_client, access_token: str):
        self._client = atlassian_client
        self._token = access_token

    async def list(
        self,
        cloud_id: str,
        *,
        query: Optional[str] = None,
        after: Optional[str] = None,
        limit: int = 50,
    ) -> tuple[list[ProjectDTO], Optional[str]]:
        start_at = _decode_cursor(after)
        payload = await self._client.search_projects(
            cloud_id,
            self._token,
            query=query,
            start_at=start_at,
            max_results=limit,
        )
        from swarm.integrations.atlassian.mappers import project_to_dto  # to avoid circular import

        values = payload.get("values", []) or []
        results = [project_to_dto(item, cloud_id) for item in values]
        is_last = bool(payload.get("isLast", True))
        next_cursor = None if is_last else _encode_cursor(start_at + len(values))
        return results, next_cursor

    async def get(self, cloud_id: str, project_id_or_key: str) -> Optional[ProjectDTO]:
        try:
            payload = await self._client.get_project(cloud_id, self._token, project_id_or_key)
        except AtlassianApiError as exc:
            if "404" in str(exc):
                return None
            raise
        from swarm.integrations.atlassian.mappers import project_to_dto  # to avoid circular import

        return project_to_dto(payload, cloud_id)

    async def create(
        self,
        cloud_id: str,
        *,
        key: str,
        name: str,
        lead_account_id: Optional[str] = None,
        description: Optional[str] = None,
        project_type_key: str = "software",
        project_template_key: str = "com.pyxis.greenhopper.jira:gh-simplified-kanban-classic",
    ) -> ProjectDTO:
        body: dict = {
            "key": key.upper(),
            "name": name,
            "projectTypeKey": project_type_key,
            "projectTemplateKey": project_template_key,
            "assigneeType": "PROJECT_LEAD",
        }
        if lead_account_id:
            body["leadAccountId"] = lead_account_id
        if description:
            body["description"] = description
        created = await self._client.create_project(cloud_id, self._token, body)
        # Re-fetch to get the canonical shape (search_projects/get return more
        # detail than create).
        full = await self._client.get_project(cloud_id, self._token, str(created.get("id")))
        from swarm.integrations.atlassian.mappers import project_to_dto  # to avoid circular import

        return project_to_dto(full, cloud_id)

    async def update(
        self,
        cloud_id: str,
        project_id_or_key: str,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Optional[ProjectDTO]:
        body: dict = {}
        if name is not None:
            body["name"] = name
        if description is not None:
            body["description"] = description
        if not body:
            return await self.get(cloud_id, project_id_or_key)
        updated = await self._client.update_project(cloud_id, self._token, project_id_or_key, body)
        if updated is None:
            return await self.get(cloud_id, project_id_or_key)
        from swarm.integrations.atlassian.mappers import project_to_dto  # to avoid circular import

        return project_to_dto(updated, cloud_id)


async def make_project_repository(
    user_id: UUID,
    session: AsyncSession,
    atlassian_client,
) -> "tuple[JiraProjectRepository, list[dict]]":
    if atlassian_client is None:
        raise JiraNotConnectedError("Atlassian integration is not configured on this server.")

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
    return JiraProjectRepository(atlassian_client, access_token), sites
