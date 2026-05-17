"""Marketing tools for content creation, draft management, publishing, and scheduling."""

import uuid
from datetime import datetime, time, timezone
from typing import Optional, Type

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from swarm.database.models.content_draft import (
    ContentDraft,
    ContentPlatform,
    ContentStatus,
)
from swarm.database.models.linkedin_credential import LinkedinCredential
from swarm.database.models.posting_schedule import PostingSchedule
from swarm.integrations.linkedin.client import LinkedinClient
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse

PLATFORM_MAP = {
    "linkedin": ContentPlatform.LNKD,
    "twitter": ContentPlatform.TWTR,
    "facebook": ContentPlatform.FB,
    "instagram": ContentPlatform.IG,
    "reddit": ContentPlatform.REDT,
}


class CreateDraftInput(BaseModel):
    content: str = Field(description="The text content of the draft post.", min_length=1)
    platform: str = Field(default="linkedin", description="Target platform: linkedin, instagram etc.")
    hashtags: list[str] = Field(default_factory=list, description="List of hashtags to include (each starting with #).")
    event_id: Optional[str] = Field(default=None, description="Optional event ID that triggered this content.")


class CreateDraftTool(SwarmBaseTool):
    name: str = "create_draft"
    description: str = "Create a new content draft for review. The draft starts in PENDING status awaiting approval."
    args_schema: Type[BaseModel] = CreateDraftInput
    tags: list = ["database_write", "content_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        content: str,
        platform: str = "linkedin",
        hashtags: Optional[list[str]] = None,
        event_id: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        content_platform = PLATFORM_MAP.get(platform.lower())
        if content_platform is None:
            return self._build_error_response(f"Unknown platform: {platform}. Valid: {', '.join(PLATFORM_MAP.keys())}")

        try:
            draft = ContentDraft(
                owner_id=self.user_id,
                platform=content_platform,
                content=content,
                hashtags=hashtags or [],
                status=ContentStatus.PENDING,
                event_id=uuid.UUID(event_id) if event_id else None,
            )
            self.session.add(draft)
            await self.session.commit()
            await self.session.refresh(draft)

            try:
                from swarm.workers.tasks.notifications import create_draft_ready_notification

                await create_draft_ready_notification(
                    self.session,
                    user_id=self.user_id,
                    draft_id=draft.id,
                    title=content[:80],
                    redis_pool=None,
                )
            except Exception:
                pass

            return self._build_success_response(
                data={
                    "draft_id": str(draft.id),
                    "platform": draft.platform.value,
                    "status": draft.status.value,
                    "content_preview": draft.content[:100],
                    "hashtags": draft.hashtags,
                }
            )
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to create draft: {e}")


class UpdateDraftInput(BaseModel):
    draft_id: str = Field(description="The UUID of the draft to update.")
    content: Optional[str] = Field(default=None, description="New text content for the draft.", min_length=1)
    hashtags: Optional[list[str]] = Field(default=None, description="Replacement list of hashtags.")
    platform: Optional[str] = Field(default=None, description="New target platform (e.g. linkedin).")


class UpdateDraftTool(SwarmBaseTool):
    name: str = "update_draft"
    description: str = "Update the content, hashtags, or platform of a PENDING draft before approval."
    args_schema: Type[BaseModel] = UpdateDraftInput
    tags: list = ["database_write", "content_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        draft_id: str,
        content: Optional[str] = None,
        hashtags: Optional[list[str]] = None,
        platform: Optional[str] = None,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        if content is None and hashtags is None and platform is None:
            return self._build_error_response("At least one field (content, hashtags, platform) must be provided.")

        try:
            stmt = select(ContentDraft).where(
                ContentDraft.id == uuid.UUID(draft_id),
                ContentDraft.owner_id == self.user_id,
            )
            result = await self.session.execute(stmt)
            draft = result.scalars().first()

            if draft is None:
                return self._build_error_response(f"Draft not found: {draft_id}")

            if draft.status != ContentStatus.PENDING:
                return self._build_error_response(
                    f"Draft cannot be edited: current status is '{draft.status.value}', expected 'pending_approval'."
                )

            if content is not None:
                draft.content = content
            if hashtags is not None:
                draft.hashtags = hashtags
            if platform is not None:
                content_platform = PLATFORM_MAP.get(platform.lower())
                if content_platform is None:
                    return self._build_error_response(
                        f"Unknown platform: {platform}. Valid: {', '.join(PLATFORM_MAP.keys())}"
                    )
                draft.platform = content_platform

            await self.session.commit()
            await self.session.refresh(draft)

            return self._build_success_response(
                data={
                    "draft_id": str(draft.id),
                    "platform": draft.platform.value,
                    "status": draft.status.value,
                    "content_preview": draft.content[:100],
                    "hashtags": draft.hashtags,
                }
            )
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to update draft: {e}")


class ListDraftsInput(BaseModel):
    status: Optional[str] = Field(
        default=None,
        description="Filter by status: draft, pending_approval, approved, in_progress, rejected, posted, failed.",
    )
    platform: Optional[str] = Field(default=None, description="Filter by platform: linkedin, twitter, etc.")
    limit: int = Field(default=10, description="Maximum number of drafts to return.", ge=1, le=50)


class ListDraftsTool(SwarmBaseTool):
    name: str = "list_drafts"
    description: str = "List content drafts with optional status and platform filters."
    args_schema: Type[BaseModel] = ListDraftsInput
    tags: list = ["database_read", "content_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        status: Optional[str] = None,
        platform: Optional[str] = None,
        limit: int = 10,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            stmt = (
                select(ContentDraft)
                .where(ContentDraft.owner_id == self.user_id)
                .order_by(ContentDraft.created_at.desc())
                .limit(limit + 1)
            )

            if status:
                try:
                    status_enum = ContentStatus(status)
                    stmt = stmt.where(ContentDraft.status == status_enum)
                except ValueError:
                    return self._build_error_response(
                        f"Invalid status: {status}. Valid: {', '.join(s.value for s in ContentStatus)}"
                    )

            if platform:
                content_platform = PLATFORM_MAP.get(platform.lower())
                if content_platform is None:
                    return self._build_error_response(
                        f"Unknown platform: {platform}. Valid: {', '.join(PLATFORM_MAP.keys())}"
                    )
                stmt = stmt.where(ContentDraft.platform == content_platform)

            result = await self.session.execute(stmt)
            drafts = list(result.scalars().all())
            has_more = len(drafts) > limit
            if has_more:
                drafts = drafts[:limit]

            return self._build_success_response(
                data={
                    "count": len(drafts),
                    "drafts": [
                        {
                            "draft_id": str(d.id),
                            "platform": d.platform.value,
                            "status": d.status.value,
                            "content_preview": d.content[:100],
                            "hashtags": d.hashtags,
                            "created_at": str(d.created_at),
                        }
                        for d in drafts
                    ],
                },
                has_more=has_more,
            )
        except Exception as e:
            return self._build_error_response(f"Failed to list drafts: {e}")


class ApproveDraftInput(BaseModel):
    draft_id: str = Field(description="The UUID of the draft to approve.")


class ApproveDraftTool(SwarmBaseTool):
    name: str = "approve_draft"
    description: str = "Approve a pending content draft for publishing."
    args_schema: Type[BaseModel] = ApproveDraftInput
    tags: list = ["database_write", "content_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(self, draft_id: str) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        try:
            stmt = select(ContentDraft).where(
                ContentDraft.id == uuid.UUID(draft_id),
                ContentDraft.owner_id == self.user_id,
            )
            result = await self.session.execute(stmt)
            draft = result.scalars().first()

            if draft is None:
                return self._build_error_response(f"Draft not found: {draft_id}")

            if draft.status != ContentStatus.PENDING:
                return self._build_error_response(
                    f"Draft cannot be approved: current status is '{draft.status.value}', expected 'pending_approval'."
                )

            draft.status = ContentStatus.APPROVED
            draft.approved_at = datetime.now(timezone.utc).replace(tzinfo=None)

            await self.session.commit()
            await self.session.refresh(draft)

            return self._build_success_response(
                data={
                    "draft_id": str(draft.id),
                    "status": draft.status.value,
                    "approved_at": str(draft.approved_at),
                    "content_preview": draft.content[:100],
                }
            )
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to approve draft: {e}")


class PublishDraftInput(BaseModel):
    draft_id: str = Field(description="The UUID of the approved draft to publish.")


class PublishDraftTool(SwarmBaseTool):
    name: str = "publish_draft"
    description: str = "Publish an approved content draft to its target platform. Currently supports LinkedIn."
    args_schema: Type[BaseModel] = PublishDraftInput
    tags: list = ["database_write", "content_management", "external_api"]
    linkedin_client: Optional[LinkedinClient] = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(self, draft_id: str) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")
        missing_user = self._require_user_id()
        if missing_user is not None:
            return missing_user

        if self.linkedin_client is None:
            return self._build_error_response("LinkedIn client not configured.")

        try:
            stmt = select(ContentDraft).where(
                ContentDraft.id == uuid.UUID(draft_id),
                ContentDraft.owner_id == self.user_id,
            )
            result = await self.session.execute(stmt)
            draft = result.scalars().first()

            if draft is None:
                return self._build_error_response(f"Draft not found: {draft_id}")

            if draft.status != ContentStatus.APPROVED:
                return self._build_error_response(
                    f"Draft cannot be published: current status is '{draft.status.value}', expected 'approved'."
                )

            if draft.platform != ContentPlatform.LNKD:
                return self._build_error_response(
                    f"Publishing to '{draft.platform.value}' is not yet supported. Only LinkedIn is available."
                )

            # Fetch active LinkedIn credential for the draft owner. Credentials
            # are per-user, so the publishing identity is always the user who
            # owns the draft (not "any active credential on the platform").
            cred_stmt = select(LinkedinCredential).where(
                LinkedinCredential.user_id == draft.owner_id,
                LinkedinCredential.is_active.is_(True),
            )
            cred_result = await self.session.execute(cred_stmt)
            credential = cred_result.scalars().first()

            if credential is None:
                return self._build_error_response(
                    "No active LinkedIn connection for the draft owner. Connect LinkedIn in Studio first."
                )

            # Check token expiry and refresh if needed
            if credential.token_expires_at and credential.token_expires_at < datetime.now(timezone.utc).replace(
                tzinfo=None
            ):
                refreshed = await self.linkedin_client.refresh_access_token(credential.refresh_token)
                if refreshed is None:
                    return self._build_error_response("Failed to refresh LinkedIn access token.")
                credential.access_token = refreshed["access_token"]
                if "refresh_token" in refreshed:
                    credential.refresh_token = refreshed["refresh_token"]

            # Publish
            post_content = draft.content
            if draft.hashtags:
                post_content += "\n\n" + " ".join(draft.hashtags)

            author_urn = f"urn:li:person:{credential.linkedin_user_id}"
            post_result = await self.linkedin_client.post_on_linkedin(
                access_token=credential.access_token,
                author_urn=author_urn,
                content=post_content,
            )

            if post_result is None:
                draft.status = ContentStatus.FAILED
                await self.session.commit()
                return self._build_error_response("LinkedIn API call failed. Draft marked as failed.")

            draft.status = ContentStatus.POSTED
            draft.platform_post_id = post_result.get("id", "")
            draft.posted_at = datetime.now(timezone.utc).replace(tzinfo=None)

            await self.session.commit()
            await self.session.refresh(draft)

            try:
                from swarm.workers.tasks.notifications import create_linkedin_published_notification

                await create_linkedin_published_notification(
                    self.session,
                    user_id=self.user_id,
                    draft_id=draft.id,
                    content_preview=draft.content[:80],
                    redis_pool=None,
                )
            except Exception:
                pass

            return self._build_success_response(
                data={
                    "draft_id": str(draft.id),
                    "status": draft.status.value,
                    "platform_post_id": draft.platform_post_id,
                    "posted_at": str(draft.posted_at),
                }
            )
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to publish draft: {e}")


class ListSchedulesInput(BaseModel):
    platform: Optional[str] = Field(default=None, description="Filter by platform name.")
    active_only: bool = Field(default=True, description="Only return active schedules.")


class ListSchedulesTool(SwarmBaseTool):
    name: str = "list_schedules"
    description: str = "List posting schedules with optional platform and active filters."
    args_schema: Type[BaseModel] = ListSchedulesInput
    tags: list = ["database_read", "content_management"]

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        platform: Optional[str] = None,
        active_only: bool = True,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")

        try:
            stmt = select(PostingSchedule)

            if active_only:
                stmt = stmt.where(PostingSchedule.is_active.is_(True))

            if platform:
                stmt = stmt.where(PostingSchedule.platform == platform.lower())

            result = await self.session.execute(stmt)
            schedules = result.scalars().all()

            return self._build_success_response(
                data={
                    "count": len(schedules),
                    "schedules": [
                        {
                            "schedule_id": str(s.id),
                            "platform": s.platform,
                            "days": s.days,
                            "post_time": str(s.post_time),
                            "timezone": s.timezone,
                            "max_posts_per_day": s.max_posts_per_day,
                            "max_posts_per_week": s.max_posts_per_week,
                            "is_active": s.is_active,
                        }
                        for s in schedules
                    ],
                }
            )
        except Exception as e:
            return self._build_error_response(f"Failed to list schedules: {e}")


class CreateScheduleInput(BaseModel):
    platform: str = Field(description="Target platform (e.g. 'linkedin').")
    days: list[str] = Field(description="Days of the week to post (e.g. ['monday', 'wednesday', 'friday']).")
    post_time: str = Field(description="Time to post in HH:MM format (24h).")
    tz: str = Field(default="Europe/Paris", description="Timezone for the posting schedule.")
    max_posts_per_day: int = Field(default=1, description="Maximum posts per day.", ge=1, le=10)
    max_posts_per_week: int = Field(default=3, description="Maximum posts per week.", ge=1, le=30)


class CreateScheduleTool(SwarmBaseTool):
    name: str = "create_schedule"
    description: str = "Create a new posting schedule for a platform."
    args_schema: Type[BaseModel] = CreateScheduleInput

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        platform: str,
        days: list[str],
        post_time: str,
        tz: str = "Europe/Paris",
        max_posts_per_day: int = 1,
        max_posts_per_week: int = 3,
    ) -> ToolResponse:
        if self.session is None:
            return self._build_error_response("Database session not initialized.")

        try:
            parsed_time = time.fromisoformat(post_time)
        except ValueError:
            return self._build_error_response(f"Invalid time format: {post_time}. Use HH:MM (24h).")

        valid_days = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}
        normalized_days = [d.lower() for d in days]
        invalid = [d for d in normalized_days if d not in valid_days]
        if invalid:
            return self._build_error_response(f"Invalid days: {', '.join(invalid)}. Use full day names.")

        try:
            schedule = PostingSchedule(
                platform=platform.lower(),
                days=normalized_days,
                post_time=parsed_time,
                timezone=tz,
                max_posts_per_day=max_posts_per_day,
                max_posts_per_week=max_posts_per_week,
                is_active=True,
            )
            self.session.add(schedule)
            await self.session.commit()
            await self.session.refresh(schedule)

            return self._build_success_response(
                data={
                    "schedule_id": str(schedule.id),
                    "platform": schedule.platform,
                    "days": schedule.days,
                    "post_time": str(schedule.post_time),
                    "timezone": schedule.timezone,
                    "max_posts_per_day": schedule.max_posts_per_day,
                    "max_posts_per_week": schedule.max_posts_per_week,
                    "is_active": schedule.is_active,
                }
            )
        except Exception as e:
            await self.session.rollback()
            return self._build_error_response(f"Failed to create schedule: {e}")
