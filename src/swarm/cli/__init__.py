import typer

from swarm.cli.db import app as db_app
from swarm.cli.dev import dev
from swarm.cli.docker import app as docker_app
from swarm.cli.finetune import finetune
from swarm.cli.lint import lint
from swarm.cli.rag import app as rag_app
from swarm.cli.test_cmd import test
from swarm.cli.webapp import webapp
from swarm.cli.worker import worker

app = typer.Typer(name="swarm", help="Swarm CLI", no_args_is_help=True)

app.add_typer(db_app, name="db", help="Database migration commands (Alembic).")
app.add_typer(docker_app, name="docker", help="Docker Compose commands.")
app.add_typer(rag_app, name="rag", help="RAG / vector-store commands.")

app.command()(dev)
app.command()(worker)
app.command(
    context_settings={"allow_extra_args": True, "ignore_unknown_options": True},
)(test)
app.command()(lint)
app.command()(finetune)
app.command()(webapp)


def main() -> None:
    app()
