"""Unit tests for marketing tools (Draft, Schedule, Publish)."""

import uuid
from datetime import datetime, time
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.database.models.content_draft import (
    ContentDraft,
    ContentPlatform,
    ContentStatus,
)
from swarm.database.models.posting_schedule import PostingSchedule
from swarm.integrations.linkedin.client import LinkedinClient
from swarm.tools.marketing_tools import (
    ApproveDraftTool,
    CreateDraftTool,
    CreateScheduleTool,
    ListDraftsTool,
    ListSchedulesTool,
    PublishDraftTool,
    UpdateDraftTool,
)

TEST_USER_ID = uuid.uuid4()

# ============================================================================
# FIXTURES
# ============================================================================


@pytest.fixture
def mock_session():
    session = AsyncMock(spec=AsyncSession)
    return session


@pytest.fixture
def mock_linkedin_client():
    client = MagicMock(spec=LinkedinClient)
    client.post_on_linkedin = AsyncMock(return_value={"id": "li-post-123"})
    client.refresh_access_token = AsyncMock(return_value={"access_token": "new-token"})
    return client


def _mock_result(first_result=None, all_results=None):
    scalars = MagicMock()
    scalars.first = MagicMock(return_value=first_result)
    scalars.all = MagicMock(return_value=all_results if all_results is not None else [])
    result = MagicMock()
    result.scalars.return_value = scalars
    return result


@pytest.fixture
def draft_id():
    return uuid.uuid4()


@pytest.fixture
def schedule_id():
    return uuid.uuid4()


# ============================================================================
# CreateDraftTool
# ============================================================================


class TestCreateDraftTool:
    async def test_create_draft_success(self, mock_session):
        tool = CreateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        test_id = uuid.uuid4()

        async def refresh_draft(obj):
            obj.id = test_id

        mock_session.refresh.side_effect = refresh_draft

        response = await tool._arun(
            content="Excited to announce our new product!",
            platform="linkedin",
            hashtags=["#innovation", "#tech"],
        )

        assert response.success is True
        assert response.data["platform"] == "linkedin"
        assert response.data["status"] == "pending_approval"
        assert response.data["hashtags"] == ["#innovation", "#tech"]
        mock_session.add.assert_called_once()
        mock_session.commit.assert_awaited_once()

    async def test_create_draft_no_session(self):
        tool = CreateDraftTool(session=None)

        response = await tool._arun(content="Test content")

        assert response.success is False
        assert "Database session not initialized" in response.error

    async def test_create_draft_invalid_platform(self, mock_session):
        tool = CreateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(content="Test content", platform="tiktok")

        assert response.success is False
        assert "Unknown platform" in response.error

    async def test_create_draft_with_event_id(self, mock_session):
        tool = CreateDraftTool(session=mock_session, user_id=TEST_USER_ID)
        event_id = str(uuid.uuid4())

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(content="Event post", event_id=event_id)

        assert response.success is True
        mock_session.add.assert_called_once()

    async def test_create_draft_db_error(self, mock_session):
        tool = CreateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.add = MagicMock(side_effect=Exception("DB connection lost"))
        mock_session.rollback = AsyncMock()

        response = await tool._arun(content="Test content")

        assert response.success is False
        assert "Failed to create draft" in response.error

    async def test_create_draft_no_event_id_stores_none(self, mock_session):
        """When no event_id is provided, the draft is created with event_id=None (no fake UUID)."""
        tool = CreateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        captured = {}

        def capture_add(obj):
            captured["draft"] = obj

        mock_session.add = MagicMock(side_effect=capture_add)

        await tool._arun(content="Post without event")

        assert "draft" in captured
        assert captured["draft"].event_id is None


# ============================================================================
# UpdateDraftTool
# ============================================================================


class TestUpdateDraftTool:
    async def test_update_content_success(self, mock_session, draft_id):
        tool = UpdateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        existing = ContentDraft(
            id=draft_id,
            owner_id=TEST_USER_ID,
            platform=ContentPlatform.LNKD,
            content="Old content",
            status=ContentStatus.PENDING,
            hashtags=[],
        )
        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=existing))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id), content="Updated content here")

        assert response.success is True
        assert existing.content == "Updated content here"
        mock_session.commit.assert_awaited_once()

    async def test_update_hashtags_success(self, mock_session, draft_id):
        tool = UpdateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        existing = ContentDraft(
            id=draft_id,
            owner_id=TEST_USER_ID,
            platform=ContentPlatform.LNKD,
            content="Content",
            status=ContentStatus.PENDING,
            hashtags=["#old"],
        )
        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=existing))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id), hashtags=["#new", "#updated"])

        assert response.success is True
        assert existing.hashtags == ["#new", "#updated"]

    async def test_update_platform_success(self, mock_session, draft_id):
        tool = UpdateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        existing = ContentDraft(
            id=draft_id,
            owner_id=TEST_USER_ID,
            platform=ContentPlatform.LNKD,
            content="Content",
            status=ContentStatus.PENDING,
            hashtags=[],
        )
        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=existing))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id), platform="twitter")

        assert response.success is True
        assert existing.platform == ContentPlatform.TWTR

    async def test_update_no_fields_returns_error(self, mock_session, draft_id):
        tool = UpdateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "At least one field" in response.error

    async def test_update_draft_not_found(self, mock_session, draft_id):
        tool = UpdateDraftTool(session=mock_session, user_id=TEST_USER_ID)
        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=None))
        mock_session.rollback = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id), content="New content")

        assert response.success is False
        assert "Draft not found" in response.error

    async def test_update_wrong_status_returns_error(self, mock_session, draft_id):
        tool = UpdateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        existing = ContentDraft(
            id=draft_id,
            owner_id=TEST_USER_ID,
            platform=ContentPlatform.LNKD,
            content="Content",
            status=ContentStatus.APPROVED,
            hashtags=[],
        )
        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=existing))
        mock_session.rollback = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id), content="New content")

        assert response.success is False
        assert "pending_approval" in response.error

    async def test_update_invalid_platform_returns_error(self, mock_session, draft_id):
        tool = UpdateDraftTool(session=mock_session, user_id=TEST_USER_ID)

        existing = ContentDraft(
            id=draft_id,
            owner_id=TEST_USER_ID,
            platform=ContentPlatform.LNKD,
            content="Content",
            status=ContentStatus.PENDING,
            hashtags=[],
        )
        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=existing))
        mock_session.rollback = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id), platform="tiktok")

        assert response.success is False
        assert "Unknown platform" in response.error

    async def test_update_no_session(self, draft_id):
        tool = UpdateDraftTool(session=None)

        response = await tool._arun(draft_id=str(draft_id), content="New content")

        assert response.success is False
        assert "Database session not initialized" in response.error


# ============================================================================
# ListDraftsTool
# ============================================================================


class TestListDraftsTool:
    async def test_list_drafts_all(self, mock_session):
        tool = ListDraftsTool(session=mock_session, user_id=TEST_USER_ID)

        drafts = [
            ContentDraft(
                id=uuid.uuid4(),
                event_id=uuid.uuid4(),
                platform=ContentPlatform.LNKD,
                content="Post one content here",
                status=ContentStatus.PENDING,
                hashtags=["#test"],
                created_at=datetime(2026, 1, 1),
            ),
            ContentDraft(
                id=uuid.uuid4(),
                event_id=uuid.uuid4(),
                platform=ContentPlatform.LNKD,
                content="Post two content here",
                status=ContentStatus.APPROVED,
                hashtags=[],
                created_at=datetime(2026, 1, 2),
            ),
        ]

        mock_session.execute = AsyncMock(return_value=_mock_result(all_results=drafts))

        response = await tool._arun()

        assert response.success is True
        assert response.data["count"] == 2
        assert len(response.data["drafts"]) == 2

    async def test_list_drafts_filter_by_status(self, mock_session):
        tool = ListDraftsTool(session=mock_session, user_id=TEST_USER_ID)

        drafts = [
            ContentDraft(
                id=uuid.uuid4(),
                event_id=uuid.uuid4(),
                platform=ContentPlatform.LNKD,
                content="Pending draft",
                status=ContentStatus.PENDING,
                hashtags=[],
                created_at=datetime(2026, 1, 1),
            ),
        ]

        mock_session.execute = AsyncMock(return_value=_mock_result(all_results=drafts))

        response = await tool._arun(status="pending_approval")

        assert response.success is True
        assert response.data["count"] == 1

    async def test_list_drafts_invalid_status(self, mock_session):
        tool = ListDraftsTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(status="nonexistent_status")

        assert response.success is False
        assert "Invalid status" in response.error

    async def test_list_drafts_invalid_platform(self, mock_session):
        tool = ListDraftsTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(platform="tiktok")

        assert response.success is False
        assert "Unknown platform" in response.error

    async def test_list_drafts_no_session(self):
        tool = ListDraftsTool(session=None)

        response = await tool._arun()

        assert response.success is False
        assert "Database session not initialized" in response.error

    async def test_list_drafts_empty(self, mock_session):
        tool = ListDraftsTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=_mock_result(all_results=[]))

        response = await tool._arun()

        assert response.success is True
        assert response.data["count"] == 0
        assert response.data["drafts"] == []


# ============================================================================
# ApproveDraftTool
# ============================================================================


class TestApproveDraftTool:
    async def test_approve_draft_success(self, mock_session, draft_id):
        tool = ApproveDraftTool(session=mock_session, user_id=TEST_USER_ID)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.LNKD,
            content="A great LinkedIn post",
            status=ContentStatus.PENDING,
            hashtags=["#test"],
        )

        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=test_draft))
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is True
        assert response.data["status"] == "approved"
        assert response.data["approved_at"] is not None
        mock_session.commit.assert_awaited_once()

    async def test_approve_draft_not_found(self, mock_session, draft_id):
        tool = ApproveDraftTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=None))

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "Draft not found" in response.error

    async def test_approve_draft_wrong_status(self, mock_session, draft_id):
        tool = ApproveDraftTool(session=mock_session, user_id=TEST_USER_ID)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.LNKD,
            content="Already approved",
            status=ContentStatus.APPROVED,
            hashtags=[],
        )

        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=test_draft))

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "cannot be approved" in response.error

    async def test_approve_draft_no_session(self):
        tool = ApproveDraftTool(session=None)

        response = await tool._arun(draft_id=str(uuid.uuid4()))

        assert response.success is False
        assert "Database session not initialized" in response.error


# ============================================================================
# PublishDraftTool
# ============================================================================


class TestPublishDraftTool:
    async def test_publish_draft_success(self, mock_session, mock_linkedin_client, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=mock_linkedin_client)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.LNKD,
            content="Ready to publish",
            status=ContentStatus.APPROVED,
            hashtags=["#launch"],
        )

        # Mock credential lookup
        mock_credential = MagicMock()
        mock_credential.linkedin_user_id = "abc123"
        mock_credential.access_token = "valid-token"
        mock_credential.refresh_token = "refresh-token"
        mock_credential.token_expires_at = datetime(2030, 1, 1)

        # First execute returns draft, second returns credential
        mock_session.execute = AsyncMock(
            side_effect=[
                _mock_result(first_result=test_draft),
                _mock_result(first_result=mock_credential),
            ]
        )
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is True
        assert response.data["status"] == "posted"
        assert response.data["platform_post_id"] == "li-post-123"
        mock_linkedin_client.post_on_linkedin.assert_awaited_once()

    async def test_publish_draft_not_found(self, mock_session, mock_linkedin_client, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=mock_linkedin_client)

        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=None))

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "Draft not found" in response.error

    async def test_publish_draft_wrong_status(self, mock_session, mock_linkedin_client, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=mock_linkedin_client)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.LNKD,
            content="Not approved yet",
            status=ContentStatus.PENDING,
            hashtags=[],
        )

        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=test_draft))

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "cannot be published" in response.error

    async def test_publish_draft_unsupported_platform(self, mock_session, mock_linkedin_client, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=mock_linkedin_client)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.TWTR,
            content="Twitter post",
            status=ContentStatus.APPROVED,
            hashtags=[],
        )

        mock_session.execute = AsyncMock(return_value=_mock_result(first_result=test_draft))

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "not yet supported" in response.error

    async def test_publish_draft_no_credentials(self, mock_session, mock_linkedin_client, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=mock_linkedin_client)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.LNKD,
            content="Ready to publish",
            status=ContentStatus.APPROVED,
            hashtags=[],
        )

        mock_session.execute = AsyncMock(
            side_effect=[
                _mock_result(first_result=test_draft),
                _mock_result(first_result=None),
            ]
        )

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "No active LinkedIn connection" in response.error

    async def test_publish_draft_no_linkedin_client(self, mock_session, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=None)

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "LinkedIn client not configured" in response.error

    async def test_publish_draft_no_session(self, mock_linkedin_client):
        tool = PublishDraftTool(session=None, linkedin_client=mock_linkedin_client)

        response = await tool._arun(draft_id=str(uuid.uuid4()))

        assert response.success is False
        assert "Database session not initialized" in response.error

    async def test_publish_draft_api_failure(self, mock_session, mock_linkedin_client, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=mock_linkedin_client)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.LNKD,
            content="Ready to publish",
            status=ContentStatus.APPROVED,
            hashtags=[],
        )

        mock_credential = MagicMock()
        mock_credential.linkedin_user_id = "abc123"
        mock_credential.access_token = "valid-token"
        mock_credential.refresh_token = "refresh-token"
        mock_credential.token_expires_at = datetime(2030, 1, 1)

        mock_session.execute = AsyncMock(
            side_effect=[
                _mock_result(first_result=test_draft),
                _mock_result(first_result=mock_credential),
            ]
        )
        mock_session.commit = AsyncMock()
        mock_linkedin_client.post_on_linkedin = AsyncMock(return_value=None)

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is False
        assert "LinkedIn API call failed" in response.error

    async def test_publish_draft_token_refresh(self, mock_session, mock_linkedin_client, draft_id):
        tool = PublishDraftTool(session=mock_session, user_id=TEST_USER_ID, linkedin_client=mock_linkedin_client)

        test_draft = ContentDraft(
            id=draft_id,
            event_id=uuid.uuid4(),
            platform=ContentPlatform.LNKD,
            content="Publish with refresh",
            status=ContentStatus.APPROVED,
            hashtags=[],
        )

        # Expired token
        mock_credential = MagicMock()
        mock_credential.linkedin_user_id = "abc123"
        mock_credential.access_token = "expired-token"
        mock_credential.refresh_token = "refresh-token"
        mock_credential.token_expires_at = datetime(2020, 1, 1)

        mock_session.execute = AsyncMock(
            side_effect=[
                _mock_result(first_result=test_draft),
                _mock_result(first_result=mock_credential),
            ]
        )
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        mock_linkedin_client.refresh_access_token = AsyncMock(
            return_value={"access_token": "refreshed-token", "refresh_token": "new-refresh"}
        )

        response = await tool._arun(draft_id=str(draft_id))

        assert response.success is True
        mock_linkedin_client.refresh_access_token.assert_awaited_once_with("refresh-token")
        assert mock_credential.access_token == "refreshed-token"


# ============================================================================
# ListSchedulesTool
# ============================================================================


class TestListSchedulesTool:
    async def test_list_schedules_all_active(self, mock_session):
        tool = ListSchedulesTool(session=mock_session, user_id=TEST_USER_ID)

        schedules = [
            PostingSchedule(
                id=uuid.uuid4(),
                platform="linkedin",
                days=["monday", "wednesday"],
                post_time=time(10, 0),
                timezone="Europe/Paris",
                max_posts_per_day=1,
                max_posts_per_week=3,
                is_active=True,
            ),
        ]

        mock_session.execute = AsyncMock(return_value=_mock_result(all_results=schedules))

        response = await tool._arun()

        assert response.success is True
        assert response.data["count"] == 1
        assert response.data["schedules"][0]["platform"] == "linkedin"

    async def test_list_schedules_empty(self, mock_session):
        tool = ListSchedulesTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.execute = AsyncMock(return_value=_mock_result(all_results=[]))

        response = await tool._arun()

        assert response.success is True
        assert response.data["count"] == 0

    async def test_list_schedules_no_session(self):
        tool = ListSchedulesTool(session=None)

        response = await tool._arun()

        assert response.success is False
        assert "Database session not initialized" in response.error


# ============================================================================
# CreateScheduleTool
# ============================================================================


class TestCreateScheduleTool:
    async def test_create_schedule_success(self, mock_session):
        tool = CreateScheduleTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        test_id = uuid.uuid4()

        async def refresh_schedule(obj):
            obj.id = test_id

        mock_session.refresh.side_effect = refresh_schedule

        response = await tool._arun(
            platform="linkedin",
            days=["Monday", "Wednesday", "Friday"],
            post_time="10:00",
        )

        assert response.success is True
        assert response.data["platform"] == "linkedin"
        assert response.data["days"] == ["monday", "wednesday", "friday"]
        assert response.data["timezone"] == "Europe/Paris"
        mock_session.add.assert_called_once()

    async def test_create_schedule_invalid_time(self, mock_session):
        tool = CreateScheduleTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(
            platform="linkedin",
            days=["monday"],
            post_time="25:99",
        )

        assert response.success is False
        assert "Invalid time format" in response.error

    async def test_create_schedule_invalid_day(self, mock_session):
        tool = CreateScheduleTool(session=mock_session, user_id=TEST_USER_ID)

        response = await tool._arun(
            platform="linkedin",
            days=["monday", "funday"],
            post_time="10:00",
        )

        assert response.success is False
        assert "Invalid days" in response.error
        assert "funday" in response.error

    async def test_create_schedule_no_session(self):
        tool = CreateScheduleTool(session=None)

        response = await tool._arun(
            platform="linkedin",
            days=["monday"],
            post_time="10:00",
        )

        assert response.success is False
        assert "Database session not initialized" in response.error

    async def test_create_schedule_custom_timezone(self, mock_session):
        tool = CreateScheduleTool(session=mock_session, user_id=TEST_USER_ID)

        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.refresh = AsyncMock()

        response = await tool._arun(
            platform="linkedin",
            days=["tuesday"],
            post_time="09:00",
            tz="America/New_York",
            max_posts_per_day=2,
            max_posts_per_week=5,
        )

        assert response.success is True
        assert response.data["timezone"] == "America/New_York"
        assert response.data["max_posts_per_day"] == 2
        assert response.data["max_posts_per_week"] == 5
