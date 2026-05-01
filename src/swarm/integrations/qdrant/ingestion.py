import hashlib
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from swarm.integrations.qdrant.client import QdrantService
from swarm.knowledge.loader import KnowledgeLoader

HEADING_PATTERN = re.compile(r"^##\s+", re.MULTILINE)


@dataclass
class DocumentChunk:
    text: str
    domain: str
    filename: str
    section_title: str
    chunk_index: int


def _stable_id(domain: str, filename: str, chunk_index: int) -> int:
    raw = f"{domain}:{filename}:{chunk_index}"
    return int(hashlib.sha256(raw.encode()).hexdigest()[:15], 16)


class DocumentIngester:
    def __init__(self, qdrant_service: QdrantService, knowledge_loader: KnowledgeLoader):
        self._qdrant = qdrant_service
        self._loader = knowledge_loader

    def compute_domain_checksum(self, domain: str) -> str:
        hasher = hashlib.sha256()
        for doc_file in self._loader.get_document_paths(domain):
            hasher.update(doc_file.name.encode("utf-8"))
            hasher.update(b"\0")
            hasher.update(doc_file.read_bytes())
            hasher.update(b"\0")
        return hasher.hexdigest()

    def chunk_document(self, filepath: Path, domain: str) -> list[DocumentChunk]:
        content = filepath.read_text(encoding="utf-8").strip()
        if not content:
            return []

        filename = filepath.stem
        sections = HEADING_PATTERN.split(content)
        chunks: list[DocumentChunk] = []

        for idx, section in enumerate(sections):
            section = section.strip()
            if not section:
                continue

            lines = section.split("\n", 1)
            section_title = lines[0].strip().rstrip("#").strip() if lines else filename
            chunks.append(
                DocumentChunk(
                    text=section,
                    domain=domain,
                    filename=filename,
                    section_title=section_title,
                    chunk_index=idx,
                )
            )

        return chunks

    def ingest_domain(self, domain: str) -> int:
        self._qdrant.ensure_collection(domain)
        doc_files = self._loader.get_document_paths(domain)

        all_chunks: list[DocumentChunk] = []
        for doc_file in doc_files:
            all_chunks.extend(self.chunk_document(doc_file, domain))

        if not all_chunks:
            logging.warning("No chunks to ingest for domain '%s'", domain)
            return 0

        documents = [chunk.text for chunk in all_chunks]
        metadata = [
            {
                "domain": chunk.domain,
                "filename": chunk.filename,
                "section_title": chunk.section_title,
                "chunk_index": str(chunk.chunk_index),
            }
            for chunk in all_chunks
        ]
        ids = [_stable_id(chunk.domain, chunk.filename, chunk.chunk_index) for chunk in all_chunks]

        self._qdrant.add_documents(
            domain=domain,
            documents=documents,
            metadata=metadata,
            ids=ids,
        )

        logging.info(
            "Ingested %d chunks into domain '%s'",
            len(all_chunks),
            domain,
        )
        return len(all_chunks)

    def ingest_domain_if_changed(self, domain: str, stored_checksum: Optional[str]) -> tuple[int, str]:
        fresh_checksum = self.compute_domain_checksum(domain)
        if stored_checksum is not None and fresh_checksum == stored_checksum:
            logging.info("Domain '%s' checksum unchanged; skipping Qdrant ingest", domain)
            return (0, fresh_checksum)
        n_chunks = self.ingest_domain(domain)
        return (n_chunks, fresh_checksum)

    def ingest_all(self) -> dict[str, int]:
        results: dict[str, int] = {}
        for domain in self._loader.list_domains():
            results[domain] = self.ingest_domain(domain)
        logging.info("Ingestion complete: %s", results)
        return results
