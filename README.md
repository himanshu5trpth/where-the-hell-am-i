<div align="center">

<img src="assets/logo.png" alt="Where the Hell Am I? logo" width="220" />

# Where the Hell Am I?

*Understand any codebase without reading 500 files.*

[![MIT license](https://img.shields.io/badge/license-MIT-287c65)](LICENSE) [![Version 0.1.0](https://img.shields.io/badge/version-0.1.0-4268b2)](#status) [![Platforms](https://img.shields.io/badge/platforms-ChatGPT%20%7C%20Codex%20%7C%20Claude%20%7C%20Antigravity-6957a0)](#platform-packages) [![CI workflow](https://img.shields.io/badge/CI-unittest-3b82f6)](.github/workflows/ci.yml)

</div>

**Where the Hell Am I?** maps any repository into an interactive offline HTML Atlas, explains how files and functions connect, traces how data moves from ingress to storage, and builds a tailored onboarding tutorial for new developers. The short command is `whereami` in the terminal and `/whereami` in hosts that support slash commands.

## Why it matters and who benefits

Opening an unfamiliar repository usually means chasing imports across dozens of directories, guessing which files are load-bearing, and hoping a small edit does not break five downstream modules. Static grep finds lines of text, not system shape. **Where the Hell Am I?** parses files into a dual file-import and function-call graph, ranks the true entrypoints and hubs, traces real data paths, and turns the result into an interactive map and guided onboarding quest.

- **Developers** orient themselves in a new codebase in minutes, inspect transitive blast radius before refactoring, and find the shortest dependency path between any two files.
- **Researchers** inspect inherited experiment codebases, pipeline repositories, and paper implementations without opening every script by hand.
- **Students** see how real applications connect UI, routes, services, and databases through concrete file-and-line traces and self-check quizzes.
- **Teams and AI agents** generate shareable offline HTML Atlases, Mermaid diagrams, and `ONBOARDING.md` guides in one command without burning context tokens reading hundreds of files.

## How it works

![Quick overview of the Where the Hell Am I? cartography workflow](assets/overview.png)

## Platform packages

| Platform | Skill location | Invocation |
| --- | --- | --- |
| Claude | `skills/whereami/SKILL.md` with `.claude-plugin/plugin.json` | `/where-the-hell-am-i:whereami` where plugin skills are supported |
| Antigravity | `skills/whereami/SKILL.md` with `plugin.json` | `/whereami` where skill slash commands are supported |
| ChatGPT / Codex | `skills/where-the-hell-am-i/SKILL.md` with `plugin.json` | Mention `Where the Hell Am I?` or `$whereami` with the target path |
| GitHub / CLI | `where-the-hell-am-i/SKILL.md` with runtime, launchers, and tests | Run `whereami --help` locally or load the skill in a compatible host |

All scripts, reference templates, and assets ship inside this single repository. The core runtime requires Python 3.10 or newer and zero third-party packages.

## Install from GitHub or direct download

One repository works for **Claude**, **Antigravity**, **ChatGPT / Codex**, and local CLI use.

```shell
# Claude (run inside Claude)
/plugin marketplace add himanshu5trpth/where-the-hell-am-i
/plugin install where-the-hell-am-i@where-the-hell-am-i-marketplace

# Antigravity (Windows PowerShell)
git clone https://github.com/himanshu5trpth/where-the-hell-am-i.git "$HOME\.gemini\config\plugins\where-the-hell-am-i"

# Antigravity (macOS / Linux)
git clone https://github.com/himanshu5trpth/where-the-hell-am-i.git ~/.gemini/config/plugins/where-the-hell-am-i

# ChatGPT / Codex (Windows PowerShell)
git clone https://github.com/himanshu5trpth/where-the-hell-am-i.git "$HOME\.codex\skills\where-the-hell-am-i"

# Local CLI install via pip
git clone https://github.com/himanshu5trpth/where-the-hell-am-i.git
cd where-the-hell-am-i
python -m pip install .
whereami --help

# Direct ZIP download
curl -L -o where-the-hell-am-i.zip https://github.com/himanshu5trpth/where-the-hell-am-i/archive/refs/heads/main.zip
```

After extracting the ZIP archive, run `python where-the-hell-am-i/scripts/whereami.py --help` or add the folder to `PATH` to call `whereami.cmd` on Windows and `sh ./whereami` on macOS or Linux.

## Quick start

Run the bundled offline demo first to inspect a complete map, data trace, and onboarding tutorial without pointing at an external project.

```shell
whereami --help
whereami --version
whereami demo --verbose
whereami demo --format html --output taskforge-atlas.html --open
whereami scan ./path/to/repo
whereami map ./path/to/repo --format html --output atlas.html --open
whereami map ./path/to/repo --format mermaid
whereami connect ./path/to/repo backend/utils/validators.py
whereami connect ./path/to/repo backend/main.py --to backend/data/task_store.py
whereami trace ./path/to/repo
whereami tour ./path/to/repo --format markdown --output ONBOARDING.md
whereami tour ./path/to/repo --interactive
whereami doctor
```

Place global flags (`--config`, `--output`, `--format`, `--max-files`, `--max-depth`, `--layer`, `--exclude`, `--open`, `--verbose`, `--quiet`, `--dry-run`) before the subcommand. Every subcommand also accepts `--help`.

## Detailed workflow

![Full component architecture showing scanner, multi-language extractors, dual graph engine, data flow tracer, tutorial builder, and offline HTML Atlas](assets/architecture.png)

1. **Scan and classify architectural layers.** The scanner honors `.gitignore`, skips build and vendor folders (`node_modules`, `.git`, `dist`, `build`, `__pycache__`, `.venv`), and assigns each file to one of eight layers: `entrypoint`, `ui`, `api`, `service`, `data`, `utility`, `config`, or `test`.
2. **Build the dual file and function graph.** Python files parse through the standard library `ast` module while JavaScript, TypeScript, JSX/TSX, Go, Rust, and SQL parse through dedicated extractors. The graph engine resolves relative and package imports, links cross-file function calls, computes load-bearing centrality, detects circular dependencies via Tarjan strongly connected components, and flags orphan modules.
3. **Explain connections and trace data flows.** `whereami connect` lists upstream callers, downstream dependencies, transitive blast radius, and shortest paths between any two files or symbols. `whereami trace` starts from HTTP routes, CLI commands, and UI handlers, walks call and import edges, and maps each hop down to database, file, or HTTP sinks.
4. **Generate the interactive HTML Atlas and onboarding quest.** `whereami map` writes a single self-contained HTML file with three synchronized tabs: a pan-and-zoom layered dependency map with node inspector and blast-radius highlighting, an interactive Data Flows view, and a 5-chapter New-Developer Tutorial with `localStorage` task progress and grounded comprehension quizzes.

## Walkthrough

Watch the end-to-end walkthrough from terminal commands (`whereami scan`, `connect`, `trace`) to the interactive offline HTML Atlas, Data Flows tab, and New-Developer Tutorial:

![Where the Hell Am I? Terminal-to-Atlas Walkthrough](assets/walkthrough.gif)

## Status

Version 0.1.0 is verified with `unittest` on Python 3.10 and newer in the `smk` Conda environment, with zero third-party runtime dependencies. A GitHub Actions CI workflow is included in `.github/workflows/ci.yml`.

## License

MIT. Copyright (c) 2026 Himanshu Tripathi.
