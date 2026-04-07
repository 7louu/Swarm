import subprocess
import sys

import typer

app = typer.Typer(no_args_is_help=True)


@app.command()
def migrate() -> None:
    """Run all pending migrations (alembic upgrade head)."""
    raise SystemExit(subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"]).returncode)


@app.command()
def revision(
    message: str = typer.Argument(..., help="Migration revision message."),
) -> None:
    """Auto-generate a new migration revision."""
    raise SystemExit(
        subprocess.run(
            [
                sys.executable,
                "-m",
                "alembic",
                "revision",
                "--autogenerate",
                "-m",
                message,
            ]
        ).returncode
    )


@app.command()
def downgrade(
    revision: str = typer.Option("-1", help="Target revision (default: one step back)."),
) -> None:
    """Downgrade the database to a previous revision."""
    raise SystemExit(subprocess.run([sys.executable, "-m", "alembic", "downgrade", revision]).returncode)


@app.command()
def status() -> None:
    """Show current migration revision."""
    raise SystemExit(subprocess.run([sys.executable, "-m", "alembic", "current"]).returncode)
