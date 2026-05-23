from pathlib import Path


def generate(*, docs_root: Path, **_) -> str:
    env_example = docs_root.parent / ".env.example"

    if not env_example.exists():
        return "_`.env.example` not found._"

    content = env_example.read_text(encoding="utf-8")

    # Group vars by their SWARM_<DOMAIN> prefix
    groups: dict[str, list[tuple[str, str]]] = {}

    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        key = key.strip()
        value = value.strip()

        parts = key.split("_")
        if len(parts) >= 3 and parts[0] == "SWARM":
            group = f"SWARM_{parts[1]}"
        elif len(parts) >= 2 and parts[0] == "SWARM":
            group = "SWARM"
        else:
            group = parts[0] if parts else "Other"

        groups.setdefault(group, []).append((key, value))

    output: list[str] = ["# Environment Variables\n", "Source: `.env.example`\n"]

    for group in sorted(groups):
        output.append(f"\n## {group}\n")
        output.append("| Variable | Default |")
        output.append("|----------|---------|")
        for key, value in groups[group]:
            display = f"`{value}`" if value else "_empty_"
            output.append(f"| `{key}` | {display} |")

    return "\n".join(output)
