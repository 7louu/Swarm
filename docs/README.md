# Docs Authoring Guide

This folder is the single source of truth for the Swarm platform engineering reference.
Every file here is version-controlled and served at `/docs` (super-admin only).

## Folder layout

```
docs/
  README.md          <- this file (not indexed as a section)
  00-overview/       <- section folder (number forces sidebar order)
    index.md         <- gives the folder node its title/summary in the tree
    glossary.md      <- child section
  01-architecture/
    index.md
    ...
  auto/              <- auto-generated at request time (no files needed here)
```

## Slug convention

The slug is the file path relative to `docs/`, with `.md` stripped, using forward slashes.
`index.md` inside a folder takes the folder slug (e.g. `docs/03-auth/index.md` -> `03-auth`).

Examples:
- `docs/03-auth/index.md`    -> `03-auth`
- `docs/03-auth/jwt.md`      -> `03-auth/jwt`
- `docs/auto/routes`         -> auto-generated, no file

## YAML frontmatter (required on every .md file)

```yaml
---
title: Human-readable title
order: 1
tags: [auth, jwt, security]
last_updated: 2026-05-23
audience: engineer
summary: One sentence. Appears in the TOC and search results.
---
```

## Section template (required structure)

Every section file must follow this template exactly:

```markdown
---
title: ...
order: ...
tags: [...]
last_updated: YYYY-MM-DD
audience: engineer
summary: ...
---

# Title

## Overview
2-4 sentences. What this is, where it sits in the system, and the single most important
thing a new engineer must know before touching it.

## Why it works this way
The decision that led here. What alternatives were considered. What constraints forced
this design. Link to `20-decisions` for the full decision log.

## How it works
Walk from an entry point (a request, a function call, a CLI command). Follow the data
flow step by step. Name every module and file as a workspace link. Add a mermaid diagram
when the flow is not obvious from prose alone.

## Key implementation details
The specific code facts a jury question might probe: exact field names, exact cookie names,
exact token types, exact table constraints, exact default values, exact enum values.

## Files
Bulleted list of every file involved, each as a workspace link with a one-line role.

## Configuration
Every env var this feature reads. Name, default, constraint, where it is checked.

## Limitations and gotchas
Candid list of what does not work, what is a placeholder, what would surprise a new engineer.

## Future work
Linked tickets or unticketed ideas. Reference `22-roadmap`.
```

## Hard rules

- No emojis anywhere in section files.
- Every file path is a workspace link, never a bare backtick string.
- Every behavioral claim cites the file that implements it.
- Mermaid diagrams use fenced ` ```mermaid ` blocks.
- Plain, direct sentences. No marketing language.
- Each section must be self-contained: a reader who lands via a search result must understand
  it without reading its neighbors first.
- The `last_updated` date must be updated whenever the section is edited.
