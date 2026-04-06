from langchain_core.tools import BaseTool as LangChainBaseTool
from sqlalchemy.ext.asyncio import AsyncSession
from swarm.tools.response import ToolResponse
from pydantic import ConfigDict
from abc import abstractmethod
from typing import Any, Dict, Optional


class SwarmBaseTool(LangChainBaseTool):
    session: Optional[AsyncSession] = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def _build_error_response(self, error: str) -> ToolResponse:
        return ToolResponse(
            success=False,
            data={},
            metadata={"tool": self.name},
            error=error,
        )

    def _build_success_response(
        self, data: Dict[str, Any], metadata: Optional[Dict[str, Any]] = None
    ) -> ToolResponse:
        base_metadata = {"tool": self.name}
        if metadata:
            base_metadata.update(metadata)
        return ToolResponse(
            success=True,
            data=data,
            metadata=base_metadata,
        )

    def _run(self, *args: Any, **kwargs: Any) -> ToolResponse:
        raise NotImplementedError("Use _arun for async execution.")

    @abstractmethod
    async def _arun(self, *args: Any, **kwargs: Any) -> ToolResponse:
        pass
