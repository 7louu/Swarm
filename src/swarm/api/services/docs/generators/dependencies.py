import json
from pathlib import Path

import tomllib


def generate(*, docs_root: Path, **_) -> str:
    repo_root = docs_root.parent
    output: list[str] = ["# Dependencies\n"]

    # Python — pyproject.toml
    pyproject = repo_root / "pyproject.toml"
    if pyproject.exists():
        try:
            with pyproject.open("rb") as f:
                data = tomllib.load(f)
            deps = data.get("project", {}).get("dependencies", [])
            output.append("## Python (`pyproject.toml`)\n")
            output.append("| Package |")
            output.append("|---------|")
            for dep in sorted(deps):
                output.append(f"| `{dep}` |")
            output.append("")
        except Exception as exc:
            output.append(f"_Could not parse `pyproject.toml`: {exc}_\n")

    # Node.js — webapp/package.json
    package_json = repo_root / "webapp" / "package.json"
    if package_json.exists():
        try:
            pkg = json.loads(package_json.read_text(encoding="utf-8"))
            prod = pkg.get("dependencies", {})
            dev = pkg.get("devDependencies", {})

            output.append("## Node.js (`webapp/package.json`)\n")
            output.append("### Production\n")
            output.append("| Package | Version |")
            output.append("|---------|---------|")
            for name, ver in sorted(prod.items()):
                output.append(f"| `{name}` | `{ver}` |")

            output.append("\n### Development\n")
            output.append("| Package | Version |")
            output.append("|---------|---------|")
            for name, ver in sorted(dev.items()):
                output.append(f"| `{name}` | `{ver}` |")
        except Exception as exc:
            output.append(f"_Could not parse `webapp/package.json`: {exc}_\n")

    return "\n".join(output)
