import subprocess
from typing import Optional

import typer

app = typer.Typer(no_args_is_help=True)

COMPOSE_FILE = "deploy/docker/compose.dev.yml"


@app.command()
def up(
    services: Optional[list[str]] = typer.Argument(None, help="Services to start (default: all)."),
    no_detach: bool = typer.Option(False, "--no-detach", help="Run in foreground instead of detached."),
) -> None:
    """Start Docker Compose services."""
    cmd = ["docker", "compose", "--env-file", ".env", "-f", COMPOSE_FILE, "up"]
    if not no_detach:
        cmd.append("-d")
    if services:
        cmd.extend(services)

    raise SystemExit(subprocess.run(cmd).returncode)


@app.command()
def down(
    volumes: bool = typer.Option(False, "--volumes", "-v", help="Remove named volumes."),
) -> None:
    """Stop Docker Compose services."""
    cmd = ["docker", "compose", "--env-file", ".env", "-f", COMPOSE_FILE, "down"]
    if volumes:
        cmd.append("-v")

    raise SystemExit(subprocess.run(cmd).returncode)
