import subprocess
import sys

import typer


def lint(
    fix: bool = typer.Option(False, "--fix", help="Auto-fix lint issues and format code."),
) -> None:
    """Run ruff linter and formatter on the codebase."""
    if fix:
        check = subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "src/"])
        fmt = subprocess.run([sys.executable, "-m", "ruff", "format", "src/"])
    else:
        check = subprocess.run([sys.executable, "-m", "ruff", "check", "src/"])
        fmt = subprocess.run([sys.executable, "-m", "ruff", "format", "--check", "src/"])

    raise SystemExit(max(check.returncode, fmt.returncode))
