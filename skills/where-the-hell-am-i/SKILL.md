---
name: where-the-hell-am-i
description: "Understand any codebase without reading 500 files. Generates an interactive codebase map (HTML Atlas, Mermaid, DOT, JSON, ASCII), explains how functions and files connect with blast-radius and shortest-path analysis, traces how data moves from ingress to sink, and creates an interactive onboarding tutorial for new developers."
---

# Where the Hell Am I? (`/whereami`)

Understand any codebase without reading 500 files.

## Quick Execution

```shell
python scripts/whereami.py scan <repo-path>
python scripts/whereami.py map <repo-path> --format html --output atlas.html
python scripts/whereami.py connect <repo-path> <file-or-symbol> [--to <other>]
python scripts/whereami.py trace <repo-path> [entry-or-symbol]
python scripts/whereami.py tour <repo-path> --format html --output onboarding.html
python scripts/whereami.py demo --verbose
```

## Workflow

1. Run `scan` to inspect repository health, reading order, hotspots, circular imports, and orphan files.
2. Run `map` to generate the interactive single-file HTML Atlas (or Mermaid/DOT/JSON).
3. Run `connect` on any file or function to inspect callers, callees, transitive blast radius, and shortest paths.
4. Run `trace` to follow data movement from HTTP routes, CLI entrypoints, or UI handlers to storage sinks.
5. Run `tour` to generate a 5-chapter onboarding quest with comprehension checks.

See `references/output-formats.md` and `references/layer-heuristics.md` for templates and scoring rules.
