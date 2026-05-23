from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class TreeNode(BaseModel):
    slug: str
    title: str
    order: int
    summary: str
    generated: bool = False
    children: list[TreeNode] = []


TreeNode.model_rebuild()


class BreadcrumbItem(BaseModel):
    slug: str
    title: str


class NeighborNodes(BaseModel):
    prev: BreadcrumbItem | None = None
    next: BreadcrumbItem | None = None


class SectionResponse(BaseModel):
    slug: str
    title: str
    body_markdown: str
    frontmatter: dict[str, Any]
    last_updated: str | None
    generated: bool
    neighbors: NeighborNodes
    breadcrumbs: list[BreadcrumbItem]


class SearchHit(BaseModel):
    slug: str
    title: str
    snippet: str
    score: float
    matched_terms: list[str]


class SearchResponse(BaseModel):
    hits: list[SearchHit]
    query: str
    total: int


class MetaResponse(BaseModel):
    doc_count: int
    generated_at: str
    build_version: str
