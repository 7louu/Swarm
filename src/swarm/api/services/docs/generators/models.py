def generate(**_) -> str:
    try:
        from sqlmodel import SQLModel

        import swarm.database.models  # noqa: F401 — ensure all models are registered

        tables = sorted(SQLModel.metadata.sorted_tables, key=lambda t: t.name)
    except Exception as exc:
        return f"_Could not load SQLModel metadata: {exc}_"

    lines = [
        "# Database Models\n",
        f"**Total tables:** {len(tables)}\n",
    ]

    for table in tables:
        lines.append(f"\n## `{table.name}`\n")
        lines.append("| Column | Type | Nullable | PK | Foreign Keys |")
        lines.append("|--------|------|----------|----|--------------|")
        for col in table.columns:
            fks = ", ".join(f"`{fk.target_fullname}`" for fk in col.foreign_keys)
            lines.append(
                f"| `{col.name}` | `{col.type}` | {'Yes' if col.nullable else 'No'} "
                f"| {'Yes' if col.primary_key else 'No'} | {fks or '-'} |"
            )
        if table.indexes:
            idx_names = ", ".join(f"`{ix.name}`" for ix in table.indexes)
            lines.append(f"\n**Indexes:** {idx_names}")

    return "\n".join(lines)
