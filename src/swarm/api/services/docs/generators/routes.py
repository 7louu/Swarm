from fastapi.routing import APIRoute


def generate(*, app, docs_root, **_) -> str:
    if app is None:
        return "_App reference not available. Call `DocsService.set_app(app)` in the lifespan._"

    lines = [
        "# API Routes\n",
        "Source: FastAPI app router at request time.\n",
        "| Method | Path | Summary | Tags |",
        "|--------|------|---------|------|",
    ]

    for route in sorted(app.routes, key=lambda r: getattr(r, "path", "")):
        if not isinstance(route, APIRoute):
            continue
        methods = ", ".join(sorted(route.methods or []))
        summary = route.summary or route.name or ""
        tags = ", ".join(route.tags or [])
        lines.append(f"| `{methods}` | `{route.path}` | {summary} | {tags} |")

    lines.append(f"\n**Total:** {sum(1 for r in app.routes if isinstance(r, APIRoute))} endpoints")
    return "\n".join(lines)
