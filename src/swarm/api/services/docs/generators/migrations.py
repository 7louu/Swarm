import re
from pathlib import Path


def generate(*, docs_root: Path, **_) -> str:
    versions_dir = docs_root.parent / "alembic" / "versions"

    if not versions_dir.exists():
        return "_Alembic versions directory not found._"

    entries: list[tuple[int, str, str, str, str]] = []

    for f in sorted(versions_dir.glob("*.py")):
        if f.name.startswith("__"):
            continue
        content = f.read_text(encoding="utf-8")

        rev_m = re.search(r'^revision\s*=\s*["\']([^"\']+)["\']', content, re.MULTILINE)
        down_m = re.search(r"^down_revision\s*=\s*(.+)$", content, re.MULTILINE)

        # Description: first non-empty line of the module docstring
        doc_m = re.search(r'^"""(.+?)"""', content, re.DOTALL)
        if doc_m:
            description = doc_m.group(1).strip().splitlines()[0]
        else:
            # Fall back to the filename without the revision prefix
            description = re.sub(r"^[0-9a-f]+_", "", f.stem).replace("_", " ")

        rev = rev_m.group(1) if rev_m else "?"
        down_raw = down_m.group(1).strip() if down_m else "None"
        # Normalise: strip quotes, handle tuple
        down_raw = re.sub(r'["\'\s()]', "", down_raw)
        down = down_raw[:12] if down_raw and down_raw != "None" else "None"

        # Use filename numeric prefix for sort order
        num_m = re.match(r"^(\d+)", f.stem)
        sort_key = int(num_m.group(1)) if num_m else 0

        entries.append((sort_key, rev, down, description, f.name))

    entries.sort(key=lambda e: e[0])

    lines = [
        "# Alembic Migrations\n",
        f"**Total:** {len(entries)} revisions\n",
        "| # | Revision | Down Revision | Description | File |",
        "|---|----------|---------------|-------------|------|",
    ]

    for i, (_, rev, down, desc, fname) in enumerate(entries, 1):
        lines.append(f"| {i} | `{rev[:12]}` | `{down}` | {desc} | `{fname}` |")

    return "\n".join(lines)
