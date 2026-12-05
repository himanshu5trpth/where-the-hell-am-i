"""Bundled realistic multi-layer sample repository (TaskForge) for `whereami demo`."""

from __future__ import annotations

from pathlib import Path

DEMO_FILES: dict[str, str] = {
    "README.md": "# TaskForge Demo\n\nMini full-stack app bundled for `whereami demo`.\n",
    "backend/main.py": '''"""TaskForge backend entrypoint that mounts routes and starts the server."""

from backend.routes.tasks import create_task_endpoint, list_tasks_endpoint
from backend.config.settings import load_settings


def boot_app():
    """Load settings and register HTTP routes."""
    cfg = load_settings()
    return {"config": cfg, "routes": [create_task_endpoint, list_tasks_endpoint]}


if __name__ == "__main__":
    boot_app()
''',
    "backend/config/settings.py": '''"""Application configuration loader."""

import os


def load_settings() -> dict:
    """Read runtime settings from environment variables."""
    return {
        "db_path": os.environ.get("TASKFORGE_DB", "taskforge.db"),
        "env": os.environ.get("TASKFORGE_ENV", "dev"),
    }
''',
    "backend/routes/tasks.py": '''"""HTTP route handlers for TaskForge tasks."""

from backend.services.task_service import create_new_task, fetch_all_tasks
from backend.utils.validators import validate_task_title


class _Router:
    def post(self, path: str):
        return lambda fn: fn

    def get(self, path: str):
        return lambda fn: fn


router = _Router()


@router.post("/api/tasks")
def create_task_endpoint(payload: dict) -> dict:
    """Accept POST /api/tasks, validate payload, and delegate to task_service."""
    title = validate_task_title(payload.get("title", ""))
    return create_new_task(title, payload.get("priority", "normal"))


@router.get("/api/tasks")
def list_tasks_endpoint() -> list[dict]:
    """Return all saved tasks."""
    return fetch_all_tasks()
''',
    "backend/services/task_service.py": '''"""Core business rules for creating and listing tasks."""

from backend.data.task_store import insert_task, select_tasks
from backend.utils.validators import normalize_priority


def create_new_task(title: str, priority: str = "normal") -> dict:
    """Normalize priority and persist a new task record."""
    clean_priority = normalize_priority(priority)
    return insert_task(title=title, priority=clean_priority)


def fetch_all_tasks() -> list[dict]:
    """Retrieve all tasks ordered by creation time."""
    return select_tasks()
''',
    "backend/data/task_store.py": '''"""SQLite persistence layer for TaskForge."""

import sqlite3
from backend.config.settings import load_settings


def insert_task(title: str, priority: str) -> dict:
    """Insert a task row into SQLite and commit."""
    cfg = load_settings()
    conn = sqlite3.connect(cfg["db_path"])
    cur = conn.cursor()
    cur.execute("INSERT INTO tasks (title, priority) VALUES (?, ?)", (title, priority))
    conn.commit()
    conn.close()
    return {"title": title, "priority": priority, "saved": True}


def select_tasks() -> list[dict]:
    """Select all task rows from SQLite."""
    cfg = load_settings()
    conn = sqlite3.connect(cfg["db_path"])
    cur = conn.cursor()
    rows = cur.execute("SELECT title, priority FROM tasks").fetchall()
    conn.close()
    return [{"title": r[0], "priority": r[1]} for r in rows]
''',
    "backend/utils/validators.py": '''"""Shared validation and normalization helpers."""


def validate_task_title(raw: str) -> str:
    """Ensure task title is non-empty and trimmed."""
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Task title cannot be empty.")
    return cleaned


def normalize_priority(priority: str) -> str:
    """Clamp priority to allowed levels."""
    allowed = {"low", "normal", "high"}
    p = (priority or "normal").strip().lower()
    return p if p in allowed else "normal"
''',
    "frontend/components/TaskBoard.tsx": '''import { submitTask, loadTasks } from "../api/client";

export function TaskBoard() {
  const handleSubmit = async (title: string) => {
    await submitTask(title);
    await loadTasks();
  };
  return (
    <div onSubmit={() => handleSubmit("Ship map")}>
      <h1>TaskForge</h1>
    </div>
  );
}
''',
    "frontend/api/client.ts": '''export async function submitTask(title: string) {
  return fetch("/api/tasks", {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

export async function loadTasks() {
  return fetch("/api/tasks");
}
''',
    "backend/utils/legacy_exporter.py": '''"""Unused CSV export helper left over from v0."""


def export_csv(rows: list[dict]) -> str:
    return "\\n".join(str(r) for r in rows)
''',
    "tests/test_tasks.py": '''"""Unit tests for TaskForge validators."""

from backend.utils.validators import validate_task_title, normalize_priority


def test_validators():
    assert validate_task_title("  Fix bug ") == "Fix bug"
    assert normalize_priority("URGENT") == "normal"
''',
}


def materialize_demo_repo(target_dir: Path) -> Path:
    """Write the bundled TaskForge demo repo into target_dir."""
    target_dir.mkdir(parents=True, exist_ok=True)
    for rel, content in DEMO_FILES.items():
        fpath = target_dir / rel
        fpath.parent.mkdir(parents=True, exist_ok=True)
        fpath.write_text(content, encoding="utf-8")
    return target_dir
