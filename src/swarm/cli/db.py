import asyncio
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


@app.command()
def create_platform_admin(
    email: str = typer.Option(..., prompt=True, help="Platform admin email address."),
    password: str = typer.Option(..., prompt=True, hide_input=True, help="Platform admin password (min 8 chars)."),
) -> None:
    """Create the first platform admin account."""
    if len(password) < 8:
        typer.echo("Error: password must be at least 8 characters.")
        raise typer.Exit(code=1)

    asyncio.run(_create_platform_admin(email, password))


async def _create_platform_admin(email: str, password: str) -> None:
    from sqlalchemy import select

    from swarm.api.auth.security import hash_password
    from swarm.database.models.user import User, UserRole
    from swarm.database.session import get_session

    async for session in get_session():
        existing = await session.execute(select(User).where(User.email == email))
        if existing.scalars().first():
            typer.echo(f"Error: a user with email {email} already exists.")
            raise typer.Exit(code=1)

        user = User(
            email=email,
            password_hash=hash_password(password),
            role=UserRole.PLATFORM_ADMIN,
            email_verified=True,
            onboarding_completed=True,
        )
        session.add(user)
        await session.commit()
        typer.echo(f"Platform admin created: {email}")
