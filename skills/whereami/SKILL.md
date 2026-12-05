---
name: whereami
description: "Understand any codebase without reading 500 files. Generates an interactive codebase map (HTML Atlas, Mermaid, DOT, JSON, ASCII), explains how functions and files connect with blast-radius and shortest-path analysis, traces how data moves from ingress to sink, and creates an interactive onboarding tutorial for new developers. Trigger on /whereami, 'where the hell am I', 'map this codebase', 'explain how these files connect', 'trace data flow', or 'create an onboarding tutorial'."
---

# Where the Hell Am I? (`/whereami`)

Understand any codebase without reading 500 files.

## When to Use

- You open an unfamiliar repository and need a fast, accurate map of its architecture.
- You want to know how specific files or functions connect, who calls them, and what breaks if you change them (blast radius).
- You need to trace how data moves from an HTTP route, CLI command, or UI component down to storage or an external API.
- You are onboarding a new developer (or yourself) and want an interactive, repo-specific tutorial with comprehension checks.

## How to Run the Bundled Script

Always prefer running the bundled zero-dependency Python script instead of manually grepping hundreds of files:

```shell
python scripts/whereami.py scan <repo-path>
python scripts/whereami.py map <repo-path> --format html --output atlas.html
python scripts/whereami.py connect <repo-path> <file-or-symbol> [--to <other>]
python scripts/whereami.py trace <repo-path> [entry-or-symbol]
python scripts/whereami.py tour <repo-path> --format html --output onboarding.html
python scripts/whereami.py demo --verbose
```

If installed globally via `pip install .`, invoke `whereami` directly with the exact same arguments.

## Standard Workflow

1. **Orient first**: Run `whereami scan <path> --format json` (or `text`) to get the reading order, layer breakdown, hotspots, cycles, and orphans.
2. **Generate the interactive map**: Run `whereami map <path> --format html --output <repo>-atlas.html` (or `--format mermaid` for inline chat diagrams).
3. **Explain connections on demand**: When the user asks about a file or function, run `whereami connect <path> <target>` (add `--to <other>` for shortest path). Report upstream callers, downstream dependencies, and transitive blast radius.
4. **Trace data movement**: Run `whereami trace <path> [entry]` to map ingress -> transforms/handoffs -> sinks with exact `file:line` citations.
5. **Deliver the onboarding tutorial**: Run `whereami tour <path> --format html` (for the interactive Atlas quest with quizzes) or `--format markdown` (for `ONBOARDING.md`).

## Output & Voice Rules

- Ground every file path, line number, fan-in count, and data-flow hop in the script output. Never invent files or call edges.
- Keep the tone sharp, dryly witty, and helpful, while keeping technical instructions and file citations crystal clear.
- Consult `references/output-formats.md` for worked input/output examples and response templates.
- Consult `references/layer-heuristics.md` when explaining how architectural layers and data sinks are classified.
