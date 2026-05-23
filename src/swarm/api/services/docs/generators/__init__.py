from pathlib import Path

from . import dependencies, env_vars, integrations, migrations, models, routes, webapp_routes

_GENERATORS = {
    "auto/routes": routes.generate,
    "auto/migrations": migrations.generate,
    "auto/env-vars": env_vars.generate,
    "auto/models": models.generate,
    "auto/webapp-routes": webapp_routes.generate,
    "auto/dependencies": dependencies.generate,
    "auto/integrations": integrations.generate,
}


def run(slug: str, app, docs_root: Path) -> str:
    gen = _GENERATORS.get(slug)
    if gen is None:
        return f"_No generator registered for `{slug}`._"
    try:
        return gen(app=app, docs_root=docs_root)
    except Exception as exc:
        return f"_Generator error for `{slug}`: {exc}_"
