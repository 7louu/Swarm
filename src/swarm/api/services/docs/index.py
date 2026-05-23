import re
from collections import defaultdict

from .loader import DocsSection

_STOP_WORDS = frozenset(["the", "a", "an", "is", "in", "of", "and", "to", "it", "for", "on", "at", "by", "be"])

TITLE_WEIGHT = 5
TAG_WEIGHT = 3
BODY_WEIGHT = 1


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in _STOP_WORDS and len(t) > 1]


class SearchIndex:
    def __init__(self) -> None:
        # token -> {slug: cumulative score}
        self._index: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        self._sections: dict[str, DocsSection] = {}

    def build(self, sections: dict[str, DocsSection]) -> None:
        self._index = defaultdict(lambda: defaultdict(float))
        self._sections = dict(sections)

        for slug, section in sections.items():
            for token in _tokenize(section.title):
                self._index[token][slug] += TITLE_WEIGHT
            for tag in section.tags:
                for token in _tokenize(tag):
                    self._index[token][slug] += TAG_WEIGHT
            # Index a portion of the body to keep memory bounded
            for token in _tokenize(section.body_markdown[:5000]):
                self._index[token][slug] += BODY_WEIGHT

    def search(self, query: str, limit: int = 20) -> list[tuple[str, float, list[str]]]:
        query_tokens = list(set(_tokenize(query)))
        if not query_tokens:
            return []

        scores: dict[str, float] = defaultdict(float)
        hits: dict[str, set[str]] = defaultdict(set)

        for token in query_tokens:
            for slug, weight in self._index.get(token, {}).items():
                scores[slug] += weight
                hits[slug].add(token)

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [(slug, score, sorted(hits[slug])) for slug, score in ranked[:limit]]
