import asyncio
import logging
from dataclasses import dataclass

from qdrant_client import QdrantClient

from swarm.integrations.qdrant.config import QdrantConfig


@dataclass
class SearchResult:
    document: str
    score: float
    metadata: dict[str, str]


class QdrantService:
    def __init__(self, config: QdrantConfig):
        self._config = config
        self._client = QdrantClient(
            host=config.host,
            port=config.port,
            grpc_port=config.grpc_port,
        )
        self._client.set_model(config.embedding_model)
        logging.info(
            "QdrantService initialized at %s:%d with model '%s'",
            config.host,
            config.port,
            config.embedding_model,
        )

    def ensure_collection(self, domain: str) -> None:
        collection_name = self._config.collection_name(domain)
        if not self._client.collection_exists(collection_name):
            self._client.create_collection(
                collection_name=collection_name,
                vectors_config=self._client.get_fastembed_vector_params(),
            )
            logging.info("Created Qdrant collection '%s'", collection_name)
        else:
            logging.info("Qdrant collection '%s' already exists", collection_name)

    def add_documents(
        self,
        domain: str,
        documents: list[str],
        metadata: list[dict[str, str]],
        ids: list[int],
    ) -> list[str | int]:
        collection_name = self._config.collection_name(domain)
        return self._client.add(
            collection_name=collection_name,
            documents=documents,
            metadata=metadata,
            ids=ids,
        )

    def search(
        self,
        domain: str,
        query_text: str,
        limit: int = 5,
    ) -> list[SearchResult]:
        collection_name = self._config.collection_name(domain)
        raw_results = self._client.query(
            collection_name=collection_name,
            query_text=query_text,
            limit=limit,
        )
        return [
            SearchResult(
                document=hit.document,
                score=hit.score,
                metadata={k: v for k, v in (hit.metadata or {}).items() if k != "document"},
            )
            for hit in raw_results
        ]

    async def search_async(
        self,
        domain: str,
        query_text: str,
        limit: int = 5,
    ) -> list[SearchResult]:
        return await asyncio.to_thread(self.search, domain, query_text, limit)

    def collection_point_count(self, domain: str) -> int:
        collection_name = self._config.collection_name(domain)
        info = self._client.get_collection(collection_name)
        return info.points_count or 0

    def health_check(self) -> None:
        self._client.get_collections()

    def close(self) -> None:
        self._client.close()
        logging.info("QdrantService connection closed")
