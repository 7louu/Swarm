import subprocess
import sys

import typer


def test(
    ctx: typer.Context,
) -> None:
    """Run the test suite (pytest). Extra args are forwarded to pytest."""
    cmd = [sys.executable, "-m", "pytest", *ctx.args]
    raise SystemExit(subprocess.run(cmd).returncode)
