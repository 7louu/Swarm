def generate(**_) -> str:
    try:
        from swarm.integrations.registry import IntegrationStatus, get_providers
    except Exception as exc:
        return f"_Could not load integration registry: {exc}_"

    providers = get_providers()
    live = [p for p in providers if p.status == IntegrationStatus.LIVE]
    soon = [p for p in providers if p.status == IntegrationStatus.COMING_SOON]

    lines = [
        "# Integration Catalog\n",
        "Source: `src/swarm/integrations/registry.py`\n",
        f"**Live:** {len(live)}   **Coming soon:** {len(soon)}\n",
        "## Live integrations\n",
        "| ID | Name | Category | Auth | Description |",
        "|----|------|----------|------|-------------|",
    ]

    for p in sorted(live, key=lambda x: x.name):
        lines.append(f"| `{p.id}` | {p.name} | {p.category.value} | {p.auth_type.value} | {p.description} |")

    lines.append("\n## Coming soon\n")
    lines.append("| ID | Name | Category |")
    lines.append("|----|------|----------|")
    for p in sorted(soon, key=lambda x: x.name):
        lines.append(f"| `{p.id}` | {p.name} | {p.category.value} |")

    return "\n".join(lines)
