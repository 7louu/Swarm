from typing import Optional, Type

from pydantic import BaseModel, ConfigDict, Field

from swarm.integrations.qdrant.client import QdrantService, SearchResult
from swarm.tools.base import SwarmBaseTool
from swarm.tools.response import ToolResponse


class KnowledgeSearchInput(BaseModel):
    query: str = Field(description="The search query to find relevant knowledge documents.")
    domain: str = Field(
        description="The knowledge domain to search in (e.g. 'support', 'sales', 'projects', 'marketing')"
    )
    top_k: int = Field(default=5, description="Maximum number of results to return.", ge=1, le=20)


class KnowledgeSearchTool(SwarmBaseTool):
    name: str = "knowledge_search"
    description: str = (
        "Search the knowledge base for relevant documents using semantic similarity. "
        "Use this when the cached context doesn't cover the question. "
        "Available domains: support, sales, projects, marketing."
    )
    args_schema: Type[BaseModel] = KnowledgeSearchInput
    qdrant_service: Optional[QdrantService] = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    async def _arun(
        self,
        query: str,
        domain: str,
        top_k: int = 5,
    ) -> ToolResponse:
        if self.qdrant_service is None:
            return self._build_error_response("QdrantService not initialized.")

        try:
            results: list[SearchResult] = await self.qdrant_service.search_async(
                domain=domain,
                query_text=query,
                limit=top_k,
            )
        except Exception as e:
            return self._build_error_response(f"Knowledge search failed: {e}")

        return self._build_success_response(
            data={
                "query": query,
                "domain": domain,
                "results": [
                    {
                        "document": r.document,
                        "score": r.score,
                        "metadata": r.metadata,
                    }
                    for r in results
                ],
                "total": len(results),
            },
        )
