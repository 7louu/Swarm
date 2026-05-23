import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from swarm.api.models.docs import (
    BreadcrumbItem,
    MetaResponse,
    NeighborNodes,
    SearchHit,
    SectionResponse,
    TreeNode,
)

from .index import SearchIndex
from .loader import _DOCS_ROOT, DocsSection, load_all_sections

if TYPE_CHECKING:
    from fastapi import FastAPI

logger = logging.getLogger(__name__)

_AUTO_SLUGS = [
    "auto/routes",
    "auto/migrations",
    "auto/env-vars",
    "auto/models",
    "auto/webapp-routes",
    "auto/dependencies",
    "auto/integrations",
]

_AUTO_TITLES = {
    "auto/routes": "API Routes",
    "auto/migrations": "Alembic Migrations",
    "auto/env-vars": "Environment Variables",
    "auto/models": "Database Models",
    "auto/webapp-routes": "Frontend Routes",
    "auto/dependencies": "Dependencies",
    "auto/integrations": "Integration Catalog",
}

_GENERATOR_TTL = 60  # seconds


class DocsService:
    def __init__(self, docs_root: Path | None = None) -> None:
        self._docs_root: Path = docs_root if docs_root is not None else _DOCS_ROOT
        self._sections: dict[str, DocsSection] = {}
        self._index = SearchIndex()
        self._app: "FastAPI | None" = None
        self._generator_cache: dict[str, tuple[float, str]] = {}

    def set_app(self, app: "FastAPI") -> None:
        """Store a reference to the FastAPI app so the routes generator can introspect it."""
        self._app = app

    def load(self) -> None:
        self._sections = load_all_sections(self._docs_root)

        for i, slug in enumerate(_AUTO_SLUGS):
            self._sections[slug] = DocsSection(
                slug=slug,
                title=_AUTO_TITLES[slug],
                order=i,
                tags=["auto", "generated"],
                summary=f"Auto-generated: {_AUTO_TITLES[slug]}",
                last_updated=None,
                audience="engineer",
                body_markdown="",
                generated=True,
                parent_slug="auto",
            )

        self._index.build(self._sections)
        logger.info("DocsService loaded %d sections", len(self._sections))

    def get_tree(self) -> list[TreeNode]:
        # Collect parent slugs — each becomes a folder node in the tree
        all_parent_slugs: set[str] = {s.parent_slug for s in self._sections.values() if s.parent_slug is not None}

        result: dict[str, TreeNode] = {}

        for parent_slug in sorted(all_parent_slugs):
            folder_section = self._sections.get(parent_slug)
            name = parent_slug.split("/")[-1]
            stripped = re.sub(r"^\d+-", "", name).replace("-", " ").title()
            result[parent_slug] = TreeNode(
                slug=parent_slug,
                title=folder_section.title if folder_section else stripped,
                order=folder_section.order if folder_section else 99,
                summary=folder_section.summary if folder_section else "",
                generated=folder_section.generated if folder_section else False,
                children=[],
            )

        for section in self._sections.values():
            if section.parent_slug is None and section.slug not in result:
                result[section.slug] = TreeNode(
                    slug=section.slug,
                    title=section.title,
                    order=section.order,
                    summary=section.summary,
                    generated=section.generated,
                    children=[],
                )

        for section in self._sections.values():
            if section.parent_slug and section.parent_slug in result:
                result[section.parent_slug].children.append(
                    TreeNode(
                        slug=section.slug,
                        title=section.title,
                        order=section.order,
                        summary=section.summary,
                        generated=section.generated,
                        children=[],
                    )
                )

        for node in result.values():
            node.children.sort(key=lambda n: (n.order, n.title))

        return sorted(result.values(), key=lambda n: (n.order, n.title))

    def get_section(self, slug: str) -> SectionResponse | None:
        section = self._sections.get(slug)
        if section is None:
            return None

        flat = self._flat_slugs()
        try:
            idx = flat.index(slug)
        except ValueError:
            idx = -1

        prev_bc: BreadcrumbItem | None = None
        next_bc: BreadcrumbItem | None = None

        if idx > 0:
            prev_s = self._sections.get(flat[idx - 1])
            if prev_s:
                prev_bc = BreadcrumbItem(slug=flat[idx - 1], title=prev_s.title)

        if 0 <= idx < len(flat) - 1:
            next_s = self._sections.get(flat[idx + 1])
            if next_s:
                next_bc = BreadcrumbItem(slug=flat[idx + 1], title=next_s.title)

        breadcrumbs: list[BreadcrumbItem] = [BreadcrumbItem(slug="", title="Docs")]
        if section.parent_slug:
            parent = self._sections.get(section.parent_slug)
            parent_title = parent.title if parent else section.parent_slug.replace("-", " ").title()
            breadcrumbs.append(BreadcrumbItem(slug=section.parent_slug, title=parent_title))
        breadcrumbs.append(BreadcrumbItem(slug=slug, title=section.title))

        return SectionResponse(
            slug=slug,
            title=section.title,
            body_markdown=self._get_body(section),
            frontmatter={
                "title": section.title,
                "order": section.order,
                "tags": section.tags,
                "last_updated": section.last_updated,
                "summary": section.summary,
                "audience": section.audience,
            },
            last_updated=section.last_updated,
            generated=section.generated,
            neighbors=NeighborNodes(prev=prev_bc, next=next_bc),
            breadcrumbs=breadcrumbs,
        )

    def search(self, query: str, limit: int = 20) -> list[SearchHit]:
        results = self._index.search(query, limit=limit)
        hits: list[SearchHit] = []
        for slug, score, matched_terms in results:
            section = self._sections.get(slug)
            if section is None:
                continue
            # Use cached body for search snippets on generated sections
            body = section.body_markdown if not section.generated else self._get_body(section)
            hits.append(
                SearchHit(
                    slug=slug,
                    title=section.title,
                    snippet=self._build_snippet(body, matched_terms),
                    score=round(score, 2),
                    matched_terms=matched_terms,
                )
            )
        return hits

    def meta(self) -> MetaResponse:
        return MetaResponse(
            doc_count=len(self._sections),
            generated_at=datetime.now(timezone.utc).isoformat(),
            build_version="0.1.0",
        )

    def reindex(self) -> None:
        self._generator_cache.clear()
        self.load()

    def _flat_slugs(self) -> list[str]:
        flat: list[str] = []
        for node in self.get_tree():
            if node.slug in self._sections:
                flat.append(node.slug)
            for child in node.children:
                flat.append(child.slug)
        return flat

    def _get_body(self, section: DocsSection) -> str:
        if not section.generated:
            return section.body_markdown
        return self._run_generator(section.slug)

    def _run_generator(self, slug: str) -> str:
        now = time.monotonic()
        cached = self._generator_cache.get(slug)
        if cached and now - cached[0] < _GENERATOR_TTL:
            return cached[1]
        from . import generators

        body = generators.run(slug, self._app, self._docs_root)
        self._generator_cache[slug] = (now, body)
        return body

    def _build_snippet(self, body: str, matched_terms: list[str], length: int = 200) -> str:
        if not body:
            return ""
        if not matched_terms:
            return body[:length] + ("..." if len(body) > length else "")
        lower_body = body.lower()
        best_pos = len(body)
        for term in matched_terms:
            pos = lower_body.find(term)
            if 0 <= pos < best_pos:
                best_pos = pos
        start = max(0, best_pos - 50)
        end = min(len(body), start + length)
        snippet = body[start:end]
        if start > 0:
            snippet = "..." + snippet
        if end < len(body):
            snippet = snippet + "..."
        return snippet
