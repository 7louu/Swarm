import subprocess
import sys

import typer


def dev(
    host: str = typer.Option("0.0.0.0", help="Bind host."),  # nosec B104
    port: int = typer.Option(8000, help="Bind port."),
    reload: bool = typer.Option(False, help="Enable auto-reload on file changes."),
) -> None:
    """Start the FastAPI development server."""
    cmd = [
        sys.executable,
        "-m",
        "uvicorn",
        "swarm.api.routes.main:app",
        "--host",
        host,
        "--port",
        str(port),
    ]
    if reload:
        cmd.append("--reload")

    raise SystemExit(subprocess.run(cmd).returncode)
