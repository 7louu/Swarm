import logging
from pathlib import Path
from typing import Optional

import typer

from swarm.integrations.qdrant.client import QdrantService
from swarm.integrations.qdrant.config import get_qdrant_config
from swarm.integrations.qdrant.ingestion import DocumentIngester
from swarm.knowledge.loader import KnowledgeLoader

app = typer.Typer(no_args_is_help=True)


@app.command()
def ingest(
    domain: Optional[str] = typer.Option(None, help="Ingest a single domain. Default: all domains."),
) -> None:
    """Ingest knowledge documents into Qdrant vector store."""
    logging.basicConfig(level=logging.INFO)

    _package_root = Path(__file__).resolve().parent.parent
    config = get_qdrant_config()
    qdrant_service = QdrantService(config)
    knowledge_loader = KnowledgeLoader(knowledge_dir=str(_package_root / "knowledge"))
    ingester = DocumentIngester(qdrant_service, knowledge_loader)

    try:
        if domain:
            available = knowledge_loader.list_domains()
            if domain not in available:
                typer.echo(f"Unknown domain '{domain}'. Available: {', '.join(available)}")
                raise typer.Exit(code=1)
            count = ingester.ingest_domain(domain)
            typer.echo(f"Ingested {count} chunks for domain '{domain}'.")
        else:
            results = ingester.ingest_all()
            for d, count in results.items():
                typer.echo(f"  {d}: {count} chunks")
            typer.echo(f"Total: {sum(results.values())} chunks across {len(results)} domains.")
    finally:
        qdrant_service.close()
