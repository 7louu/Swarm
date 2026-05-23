from pathlib import Path


def generate(*, docs_root: Path, **_) -> str:
    app_dir = docs_root.parent / "webapp" / "src" / "app"

    if not app_dir.exists():
        return "_`webapp/src/app/` not found._"

    lines = [
        "# Frontend Routes\n",
        "Source: `webapp/src/app/` (Next.js App Router).\n",
        "| URL Path | File | Type |",
        "|----------|------|------|",
    ]

    for page_file in sorted(app_dir.rglob("page.tsx")):
        rel = page_file.relative_to(app_dir)
        parts = list(rel.parts)

        url_parts: list[str] = []
        for part in parts[:-1]:  # exclude "page.tsx"
            if part.startswith("(") and part.endswith(")"):
                # Route group — invisible in the URL
                continue
            url_parts.append(part)

        url = "/" + "/".join(url_parts) if url_parts else "/"
        route_type = "dynamic" if any("[" in p for p in parts) else "static"
        lines.append(f"| `{url}` | `{rel.as_posix()}` | {route_type} |")

    return "\n".join(lines)
