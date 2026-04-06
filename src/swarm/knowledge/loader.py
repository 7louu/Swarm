from pathlib import Path
import logging

DOCUMENT_SEPARATOR = "\n\n---\n\n"


class KnowledgeLoader:

    def __init__(self, knowledge_dir: str):
        self._base_path = Path(knowledge_dir)
        if not self._base_path.is_dir():
            raise FileNotFoundError(f"Knowledge directory not found: {self._base_path}")

    def list_domains(self) -> list[str]:
        return sorted([
            entry.name
            for entry in self._base_path.iterdir()
            if entry.is_dir() and not entry.name.startswith("_")
        ])

    def list_documents(self, domain: str) -> list[str]:
        domain_path = self._domain_path(domain)
        return sorted([
            f.name for f in domain_path.iterdir() if f.suffix == ".md"
        ])

    def get_document_paths(self, domain: str) -> list[Path]:
        domain_path = self._domain_path(domain)
        return sorted(domain_path.glob("*.md"))

    def load_domain(self, domain: str) -> str:
        domain_path = self._domain_path(domain)
        doc_files = sorted(domain_path.glob("*.md"))

        if not doc_files:
            logging.warning("No .md documents found in domain '%s'", domain)
            return ""

        sections: list[str] = []
        for doc_file in doc_files:
            content = doc_file.read_text(encoding="utf-8").strip()
            if content:
                sections.append(f"[{doc_file.stem}]\n{content}")

        assembled = DOCUMENT_SEPARATOR.join(sections)
        logging.info(
            "Loaded %d documents for domain '%s' (%d chars)",
            len(sections), domain, len(assembled),
        )
        return assembled

    def load_all_domains(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for domain in self.list_domains():
            result[domain] = self.load_domain(domain)
        return result

    def _domain_path(self, domain: str) -> Path:
        domain_path = self._base_path / domain
        if not domain_path.is_dir():
            raise FileNotFoundError(f"Domain directory not found: {domain_path}")
        return domain_path
