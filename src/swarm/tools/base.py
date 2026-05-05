import logging
from abc import abstractmethod
from typing import Any, Dict, Optional
from uuid import UUID

from langchain_core.tools import BaseTool as LangChainBaseTool
from pydantic import ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from swarm.integrations.atlassian.client import AtlassianClient
from swarm.integrations.hubspot.client import HubspotClient
from swarm.tools.response import ToolResponse

logger = logging.getLogger(__name__)


class SwarmBaseTool(LangChainBaseTool):
    session: Optional[AsyncSession] = None
    user_id: Optional[UUID] = None
    hubspot_client: Optional[HubspotClient] = None
    atlassian_client: Optional[AtlassianClient] = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _require_user_id(self) -> Optional[ToolResponse]:
        if self.user_id is None:
            return self._build_error_response("Tool invoked without an authenticated user context.")
        return None

    def _build_error_response(self, error: str) -> ToolResponse:
        logger.warning("tool=%s error: %s", self.name, error)
        return ToolResponse(
            success=False,
            data={},
            metadata={"tool": self.name},
            error=error,
        )

    def _build_success_response(
        self,
        data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None,
        *,
        has_more: bool = False,
    ) -> ToolResponse:
        base_metadata = {"tool": self.name}
        if metadata:
            base_metadata.update(metadata)
        logger.debug("tool=%s success has_more=%s", self.name, has_more)
        return ToolResponse(
            success=True,
            data=data,
            metadata=base_metadata,
            has_more=has_more,
        )

    def _run(self, *args: Any, **kwargs: Any) -> ToolResponse:
        raise NotImplementedError("Use _arun for async execution.")

    @abstractmethod
    async def _arun(self, *args: Any, **kwargs: Any) -> ToolResponse:
        pass
