from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from swarm.agents.agent_utils import (
    _extract_last_user_message,
    _format_rag_results,
    _retrieve_knowledge,
)
from swarm.integrations.qdrant.client import SearchResult
from swarm.integrations.qdrant.ingestion import DocumentIngester
from swarm.knowledge.loader import KnowledgeLoader


@pytest.fixture
def knowledge_dir(tmp_path: Path) -> Path:
    domain = tmp_path / "support"
    domain.mkdir()
    (domain / "faq.md").write_text(
        "# FAQ\n\n## Login Issues\n\nReset your password.\n\n## Errors\n\nCheck logs.",
        encoding="utf-8",
    )
    return tmp_path


class TestKnowledgeLoader:
    def test_load_domain_returns_content(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        content = loader.load_domain("support")
        assert "Login Issues" in content
        assert "[faq]" in content

    def test_load_domain_missing_raises(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        with pytest.raises(FileNotFoundError):
            loader.load_domain("nonexistent")


class TestDocumentIngester:
    def test_chunk_document_splits_on_headings(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        ingester = DocumentIngester(qdrant_service=MagicMock(), knowledge_loader=loader)
        chunks = ingester.chunk_document(knowledge_dir / "support" / "faq.md", "support")
        assert len(chunks) >= 2
        titles = [c.section_title for c in chunks]
        assert any("Login" in t for t in titles)

    def test_compute_domain_checksum_is_deterministic(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        ingester = DocumentIngester(qdrant_service=MagicMock(), knowledge_loader=loader)
        first = ingester.compute_domain_checksum("support")
        second = ingester.compute_domain_checksum("support")
        assert first == second
        assert len(first) == 64

    def test_compute_domain_checksum_changes_on_edit(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        ingester = DocumentIngester(qdrant_service=MagicMock(), knowledge_loader=loader)
        before = ingester.compute_domain_checksum("support")
        (knowledge_dir / "support" / "faq.md").write_text("# Different\n", encoding="utf-8")
        after = ingester.compute_domain_checksum("support")
        assert before != after

    def test_ingest_domain_if_changed_skips_when_unchanged(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        qdrant = MagicMock()
        ingester = DocumentIngester(qdrant_service=qdrant, knowledge_loader=loader)
        checksum = ingester.compute_domain_checksum("support")
        n, returned = ingester.ingest_domain_if_changed("support", checksum)
        assert n == 0
        assert returned == checksum
        qdrant.ensure_collection.assert_not_called()
        qdrant.add_documents.assert_not_called()

    def test_ingest_domain_if_changed_runs_when_stored_is_none(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        qdrant = MagicMock()
        qdrant.add_documents.return_value = []
        ingester = DocumentIngester(qdrant_service=qdrant, knowledge_loader=loader)
        n, checksum = ingester.ingest_domain_if_changed("support", None)
        assert n > 0
        assert len(checksum) == 64
        qdrant.ensure_collection.assert_called_once()
        qdrant.add_documents.assert_called_once()

    def test_ingest_domain_if_changed_runs_when_checksum_differs(self, knowledge_dir: Path):
        loader = KnowledgeLoader(str(knowledge_dir))
        qdrant = MagicMock()
        qdrant.add_documents.return_value = []
        ingester = DocumentIngester(qdrant_service=qdrant, knowledge_loader=loader)
        n, checksum = ingester.ingest_domain_if_changed("support", "stale-checksum")
        assert n > 0
        assert checksum != "stale-checksum"
        qdrant.add_documents.assert_called_once()


class TestFormatRagResults:
    def test_empty_returns_empty_string(self):
        assert _format_rag_results([]) == ""

    def test_includes_section_titles_and_sources(self):
        results = [
            SearchResult(
                document="Reset your password.",
                score=0.9,
                metadata={"section_title": "Login", "filename": "faq"},
            ),
            SearchResult(
                document="Check logs.",
                score=0.8,
                metadata={"section_title": "Errors", "filename": "faq"},
            ),
        ]
        formatted = _format_rag_results(results)
        assert "[1] Login (source: faq)" in formatted
        assert "[2] Errors (source: faq)" in formatted
        assert "Reset your password." in formatted
        assert "Check logs." in formatted

    def test_handles_missing_metadata(self):
        results = [SearchResult(document="text", score=0.5, metadata={})]
        formatted = _format_rag_results(results)
        assert "section" in formatted
        assert "unknown" in formatted


class TestExtractLastUserMessage:
    def test_returns_last_human(self):
        from langchain_core.messages import AIMessage, HumanMessage

        msgs = [HumanMessage(content="first"), AIMessage(content="reply"), HumanMessage(content="second")]
        assert _extract_last_user_message(msgs) == "second"

    def test_returns_none_when_no_human(self):
        from langchain_core.messages import AIMessage

        assert _extract_last_user_message([AIMessage(content="hi")]) is None

    def test_skips_empty_human(self):
        from langchain_core.messages import HumanMessage

        msgs = [HumanMessage(content="real"), HumanMessage(content="   ")]
        assert _extract_last_user_message(msgs) == "real"


class TestRetrieveKnowledge:
    @pytest.mark.asyncio
    async def test_qdrant_unavailable_falls_back_to_full_text(self):
        redis = AsyncMock()
        redis.get_knowledge = AsyncMock(return_value="full text content")
        result = await _retrieve_knowledge(
            domain="support",
            user_message="how do I reset my password",
            qdrant_service=None,
            redis_store=redis,
            session_id="s1",
        )
        assert result == "full text content"
        redis.get_knowledge.assert_awaited_once_with("support")

    @pytest.mark.asyncio
    async def test_no_user_message_falls_back_to_full_text(self):
        redis = AsyncMock()
        redis.get_knowledge = AsyncMock(return_value="full text")
        qdrant = MagicMock()
        qdrant.search_async = AsyncMock()
        result = await _retrieve_knowledge(
            domain="support",
            user_message=None,
            qdrant_service=qdrant,
            redis_store=redis,
            session_id="s1",
        )
        assert result == "full text"
        qdrant.search_async.assert_not_called()

    @pytest.mark.asyncio
    async def test_rag_cache_hit_short_circuits_qdrant(self):
        redis = AsyncMock()
        redis.get_rag_cache = AsyncMock(return_value="cached chunks")
        qdrant = MagicMock()
        qdrant.search_async = AsyncMock()
        result = await _retrieve_knowledge(
            domain="support",
            user_message="reset password",
            qdrant_service=qdrant,
            redis_store=redis,
            session_id="s1",
        )
        assert result == "cached chunks"
        qdrant.search_async.assert_not_called()

    @pytest.mark.asyncio
    async def test_rag_cache_miss_queries_qdrant_and_writes_cache(self):
        redis = AsyncMock()
        redis.get_rag_cache = AsyncMock(return_value=None)
        redis.set_rag_cache = AsyncMock()
        qdrant = MagicMock()
        qdrant.search_async = AsyncMock(
            return_value=[
                SearchResult(
                    document="Reset your password.",
                    score=0.9,
                    metadata={"section_title": "Login", "filename": "faq"},
                )
            ]
        )
        result = await _retrieve_knowledge(
            domain="support",
            user_message="reset password",
            qdrant_service=qdrant,
            redis_store=redis,
            session_id="s1",
        )
        assert "Reset your password." in result
        qdrant.search_async.assert_awaited_once()
        redis.set_rag_cache.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_qdrant_search_error_falls_back_to_full_text(self):
        redis = AsyncMock()
        redis.get_rag_cache = AsyncMock(return_value=None)
        redis.get_knowledge = AsyncMock(return_value="fallback text")
        qdrant = MagicMock()
        qdrant.search_async = AsyncMock(side_effect=RuntimeError("qdrant down"))
        result = await _retrieve_knowledge(
            domain="support",
            user_message="reset password",
            qdrant_service=qdrant,
            redis_store=redis,
            session_id="s1",
        )
        assert result == "fallback text"

    @pytest.mark.asyncio
    async def test_no_results_falls_back_to_full_text(self):
        redis = AsyncMock()
        redis.get_rag_cache = AsyncMock(return_value=None)
        redis.get_knowledge = AsyncMock(return_value="full text")
        qdrant = MagicMock()
        qdrant.search_async = AsyncMock(return_value=[])
        result = await _retrieve_knowledge(
            domain="support",
            user_message="reset password",
            qdrant_service=qdrant,
            redis_store=redis,
            session_id="s1",
        )
        assert result == "full text"


class TestMarketingKnowledgePath:
    """Verify that the marketing knowledge domain resolves to real files on disk."""

    def test_marketing_domain_loads(self):
        knowledge_dir = Path(__file__).parents[1] / "src" / "swarm" / "knowledge"
        loader = KnowledgeLoader(str(knowledge_dir))
        content = loader.load_domain("marketing")
        assert content, "marketing domain returned empty content"

    def test_marketing_domain_lists_documents(self):
        knowledge_dir = Path(__file__).parents[1] / "src" / "swarm" / "knowledge"
        loader = KnowledgeLoader(str(knowledge_dir))
        docs = loader.list_documents("marketing")
        assert len(docs) >= 1, "expected at least one .md file in knowledge/marketing/"
        assert all(d.endswith(".md") for d in docs)
