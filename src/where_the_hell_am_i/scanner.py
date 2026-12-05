"""Repository file scanner with .gitignore support and architectural layer classification."""

from __future__ import annotations

import fnmatch
import json
import os
from pathlib import Path
from typing import Any

DEFAULT_IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    ".env",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "out",
    "target",
    "vendor",
    "coverage",
    ".idea",
    ".vscode",
    ".tox",
    ".eggs",
    "egg-info",
    ".whereami",
}

EXTENSION_LANGUAGES: dict[str, str] = {
    ".py": "python",
    ".pyi": "python",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".kt": "kotlin",
    ".rb": "ruby",
    ".php": "php",
    ".cs": "csharp",
    ".c": "c",
    ".h": "c",
    ".cpp": "cpp",
    ".hpp": "cpp",
    ".sql": "sql",
    ".sh": "shell",
    ".bash": "shell",
    ".ps1": "powershell",
    ".yaml": "config",
    ".yml": "config",
    ".toml": "config",
    ".json": "config",
}

CODE_LANGUAGES = {
    "python",
    "javascript",
    "typescript",
    "go",
    "rust",
    "java",
    "kotlin",
    "ruby",
    "php",
    "csharp",
    "c",
    "cpp",
    "sql",
    "shell",
    "powershell",
}

LAYER_ORDER = [
    "entrypoint",
    "ui",
    "api",
    "service",
    "data",
    "utility",
    "config",
    "test",
]

LAYER_DESCRIPTIONS = {
    "entrypoint": "Bootstraps the app, CLI commands, or server startup.",
    "ui": "User interface components, pages, views, and frontend state.",
    "api": "HTTP routes, controllers, handlers, and request boundaries.",
    "service": "Core business logic, domain workflows, and orchestration.",
    "data": "Database models, schemas, queries, repositories, and storage.",
    "utility": "Shared helpers, formatting, logging, and cross-cutting utilities.",
    "config": "Configuration, settings, build manifests, and environment setup.",
    "test": "Automated tests, fixtures, and verification suites.",
}


def load_config(root: Path, config_path: str | None = None) -> dict[str, Any]:
    """Load optional .whereamirc.json or user-specified JSON config."""
    candidates: list[Path] = []
    if config_path:
        candidates.append(Path(config_path))
    else:
        candidates.append(root / ".whereamirc.json")
        candidates.append(root / "whereami.json")
    for candidate in candidates:
        if candidate.is_file():
            try:
                return json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return {}
    return {}


def load_gitignore_patterns(root: Path) -> list[str]:
    gitignore = root / ".gitignore"
    patterns: list[str] = []
    if not gitignore.is_file():
        return patterns
    try:
        for raw in gitignore.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith("!"):
                continue
            patterns.append(line.rstrip("/"))
    except OSError:
        return []
    return patterns


def _matches_any(rel_posix: str, name: str, patterns: list[str]) -> bool:
    for pat in patterns:
        if not pat:
            continue
        if fnmatch.fnmatch(rel_posix, pat) or fnmatch.fnmatch(name, pat):
            return True
        if "/" not in pat and any(fnmatch.fnmatch(part, pat) for part in rel_posix.split("/")):
            return True
        if fnmatch.fnmatch(rel_posix, f"{pat}/*") or fnmatch.fnmatch(rel_posix, f"*/{pat}/*"):
            return True
    return False


def classify_layer(rel_posix: str, language: str, text_sample: str = "") -> str:
    """Classify a file into an architectural layer using path and content signals."""
    lower = rel_posix.lower()
    parts = lower.split("/")
    filename = parts[-1]
    stem = Path(filename).stem

    # 1. Tests first so test files don't masquerade as production layers.
    if (
        any(p in {"test", "tests", "__tests__", "spec", "specs", "fixtures"} for p in parts[:-1])
        or filename.startswith("test_")
        or filename.endswith(("_test.py", "_test.go", ".test.ts", ".test.tsx", ".test.js", ".spec.ts", ".spec.js"))
    ):
        return "test"

    # 2. Pure config files.
    if language == "config" or stem in {"config", "settings", "env", "constants", "makefile", "dockerfile"} or any(
        p in {"config", "configs", "settings", "infra", "deploy", ".github"} for p in parts[:-1]
    ):
        return "config"

    # 3. Entrypoints.
    if stem in {"main", "cli", "app", "server", "index", "manage", "wsgi", "asgi", "__main__", "entrypoint", "run"}:
        if any(p in {"components", "pages", "views", "ui", "frontend"} for p in parts[:-1]):
            return "ui"
        if any(p in {"routes", "api", "routers", "controllers", "endpoints"} for p in parts[:-1]):
            return "api"
        return "entrypoint"

    # 4. UI / Frontend.
    if (
        filename.endswith((".tsx", ".jsx", ".vue", ".svelte"))
        or any(p in {"ui", "frontend", "web", "client", "components", "pages", "views", "screens", "hooks", "styles"} for p in parts[:-1])
    ):
        return "ui"

    # 5. API / Routes / Controllers.
    if any(p in {"api", "routes", "routers", "controllers", "endpoints", "handlers", "graphql", "http"} for p in parts[:-1]) or any(
        tok in stem for tok in ("route", "router", "controller", "endpoint", "handler", "api", "middleware")
    ):
        return "api"

    # 6. Data / Persistence / Models.
    if (
        language == "sql"
        or any(p in {"db", "database", "data", "models", "schemas", "migrations", "repositories", "repo", "store", "storage", "orm"} for p in parts[:-1])
        or any(tok in stem for tok in ("model", "schema", "store", "storage", "repo", "repository", "database", "db", "sqlite", "postgres", "prisma"))
    ):
        return "data"

    # 7. Services / Core logic.
    if any(p in {"services", "service", "core", "domain", "engine", "engines", "workflows", "pipelines", "agents", "analyzers"} for p in parts[:-1]) or any(
        tok in stem for tok in ("service", "engine", "manager", "worker", "processor", "tracer", "analyzer", "builder", "generator", "orchestrator")
    ):
        return "service"

    # 8. Utilities.
    if any(p in {"utils", "util", "helpers", "helper", "common", "shared", "lib", "libs"} for p in parts[:-1]) or any(
        tok in stem for tok in ("util", "helper", "common", "shared", "format", "logger", "log", "voice", "reporter")
    ):
        return "utility"

    # Content-based fallback signals.
    sample_lower = text_sample[:4000].lower()
    if 'if __name__ == "__main__"' in text_sample or "if __name__ == '__main__'" in text_sample or "argparse.argumentparser" in sample_lower:
        return "entrypoint"
    if any(sig in sample_lower for sig in ("@app.get", "@app.post", "@router.", "app.get(", "app.post(", "fastapi(", "flask(")):
        return "api"
    if any(sig in sample_lower for sig in ("sqlite3", "sqlalchemy", "create table", "insert into", "select ", "prisma.", "mongoose.")):
        return "data"
    if any(sig in sample_lower for sig in ("usestate(", "useeffect(", "export default function", "return (<")):
        return "ui"

    return "service"


def scan_repository(
    root_path: str | Path,
    *,
    max_files: int = 500,
    exclude_patterns: list[str] | None = None,
    layer_filter: str | None = None,
    include_configs: bool = False,
) -> tuple[list[tuple[Path, str, str]], int]:
    """Return list of (abs_path, rel_posix, language) and count of skipped files."""
    root = Path(root_path).resolve()
    if not root.exists():
        raise FileNotFoundError(f"Target path does not exist: {root}")
    if root.is_file():
        ext = root.suffix.lower()
        lang = EXTENSION_LANGUAGES.get(ext, "text")
        return [(root, root.name, lang)], 0

    gitignore_patterns = load_gitignore_patterns(root)
    extra_excludes = list(exclude_patterns or [])
    all_excludes = gitignore_patterns + extra_excludes

    collected: list[tuple[Path, str, str]] = []
    skipped = 0

    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        rel_dir_posix = "" if str(rel_dir) == "." else rel_dir.as_posix()

        # Prune ignored directories in place.
        kept_dirs: list[str] = []
        for d in sorted(dirnames):
            if d in DEFAULT_IGNORED_DIRS or d.endswith(".egg-info"):
                skipped += 1
                continue
            d_rel = f"{rel_dir_posix}/{d}" if rel_dir_posix else d
            if _matches_any(d_rel, d, all_excludes):
                skipped += 1
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            fpath = Path(dirpath) / fname
            ext = fpath.suffix.lower()
            lang = EXTENSION_LANGUAGES.get(ext)
            if not lang:
                continue
            if lang == "config" and not include_configs and fname not in {"package.json", "pyproject.toml", "Cargo.toml", "go.mod"}:
                continue
            rel_posix = f"{rel_dir_posix}/{fname}" if rel_dir_posix else fname
            if _matches_any(rel_posix, fname, all_excludes):
                skipped += 1
                continue
            try:
                if fpath.stat().st_size > 1_000_000:
                    skipped += 1
                    continue
            except OSError:
                skipped += 1
                continue

            if layer_filter:
                estimated_layer = classify_layer(rel_posix, lang)
                if estimated_layer != layer_filter.lower():
                    continue

            collected.append((fpath, rel_posix, lang))
            if len(collected) >= max_files:
                return collected, skipped

    return collected, skipped
