import subprocess
import sys
from pathlib import Path
from typing import Optional

import typer


def webapp(
    port: Optional[int] = typer.Option(None, help="Port to run the dev server on."),
) -> None:
    """Start the Next.js webapp dev server."""
    webapp_dir = Path.cwd() / "webapp"
    if not webapp_dir.exists():
        typer.echo("webapp/ directory not found. Run this command from the project root.")
        raise SystemExit(1)
    cmd = ["pnpm", "dev"]
    if port is not None:
        cmd += ["--", "--port", str(port)]
    try:
        if sys.platform == "win32":
            cmd = ["cmd", "/c"] + cmd
        returncode = subprocess.run(cmd, cwd=webapp_dir).returncode
    except KeyboardInterrupt:
        returncode = 130
    raise SystemExit(returncode)
