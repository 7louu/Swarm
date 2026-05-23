import logging
import re
from dataclasses import dataclass
from pathlib import Path

import frontmatter

logger = logging.getLogger(__name__)

# Repo root / docs  (this file lives at src/swarm/api/services/docs/loader.py)
_DOCS_ROOT = Path(__file__).resolve().parents[5] / "docs"


@dataclass
class DocsSection:
    slug: str
    title: str
    order: int
    tags: list[str]
    summary: str
    last_updated: str | None
    audience: str
    body_markdown: str
    generated: bool = False
    parent_slug: str | None = None


def _order_from_slug(slug: str) -> int:
    name = slug.split("/")[-1]
    m = re.match(r"^(\d+)", name)
    return int(m.group(1)) if m else 99


def _slug_from_path(path: Path, docs_root: Path) -> str:
    rel = path.relative_to(docs_root)
    parts = list(rel.parts)
    # Strip .md extension from the last part
    parts[-1] = parts[-1].removesuffix(".md")
    # Collapse index files: docs/03-auth/index.md -> slug "03-auth"
    if parts[-1] == "index" and len(parts) > 1:
        parts = parts[:-1]
    return "/".join(parts)


def _title_from_slug(slug: str) -> str:
    name = slug.split("/")[-1]
    name = re.sub(r"^\d+-", "", name)
    return name.replace("-", " ").title()


def load_all_sections(docs_root: Path = _DOCS_ROOT) -> dict[str, DocsSection]:
    sections: dict[str, DocsSection] = {}

    if not docs_root.exists():
        logger.warning("docs/ folder not found at %s; no disk sections loaded", docs_root)
        return sections

    for md_file in sorted(docs_root.rglob("*.md")):
        if md_file.name == "README.md":
            continue

        try:
            post = frontmatter.load(str(md_file))
        except Exception as exc:
            logger.warning("Failed to parse frontmatter in %s: %s", md_file, exc)
            continue

        slug = _slug_from_path(md_file, docs_root)
        parts = slug.split("/")
        parent_slug = "/".join(parts[:-1]) if len(parts) > 1 else None

        title = str(post.get("title", "")).strip() or _title_from_slug(slug)
        order = int(post.get("order", _order_from_slug(slug)))
        tags_raw = post.get("tags", [])
        tags = list(tags_raw) if isinstance(tags_raw, (list, tuple)) else []
        last_updated_raw = post.get("last_updated")
        last_updated = str(last_updated_raw) if last_updated_raw else None

        sections[slug] = DocsSection(
            slug=slug,
            title=title,
            order=order,
            tags=tags,
            summary=str(post.get("summary", "")),
            last_updated=last_updated,
            audience=str(post.get("audience", "engineer")),
            body_markdown=post.content,
            generated=False,
            parent_slug=parent_slug,
        )

    return sections
