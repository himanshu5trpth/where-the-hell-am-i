# Worked Output Formats & Response Templates

Use these templates to structure consistent, citation-backed responses when running `/whereami`.

## 1. Worked Example — `whereami scan`

**Input**: `whereami scan ./taskforge-demo`

**Output structure**:
```text
=== Where the Hell Am I? :: taskforge-demo ===
Files mapped : 10 (142 LOC, 0 skipped)
Connections  : 11 file imports | 9 function calls
Health score : 96/100 — Clean Cartography

Start Reading Here (Top Entrypoints & Hubs):
  1. backend/main.py [entrypoint] (fan-in:0, fan-out:2) — TaskForge backend entrypoint.
  2. backend/routes/tasks.py [api] (fan-in:1, fan-out:2) — HTTP route handlers for TaskForge tasks.
  3. backend/utils/validators.py [utility] (fan-in:3, fan-out:0) — Shared validation helpers.
```

## 2. Worked Example — `whereami connect`

**Input**: `whereami connect ./taskforge-demo backend/utils/validators.py`

**Output structure**:
- **Role**: Shared validation and normalization helpers (`utility` layer).
- **Who imports this (Upstream)**: `backend/routes/tasks.py`, `backend/services/task_service.py`, `tests/test_tasks.py`.
- **What this imports (Downstream)**: None (leaf module).
- **Transitive blast radius**: 4 files (`backend/main.py`, `backend/routes/tasks.py`, `backend/services/task_service.py`, `tests/test_tasks.py`).

## 3. Worked Example — `whereami trace`

**Input**: `whereami trace ./taskforge-demo create_task`

**Output structure**:
1. `[INGRESS ]` `backend/routes/tasks.py:21 :: create_task_endpoint()` — Receives input via `POST /api/tasks`
2. `[HANDOFF ]` `backend/services/task_service.py:7 :: create_new_task()` — Normalizes priority and delegates
3. `[SINK    ]` `backend/data/task_store.py:7 :: insert_task()` — Database/file write (`INSERT INTO tasks`)

## 4. JSON Output Schema (`--format json`)

Top-level keys returned by `whereami map --format json` and `whereami demo --format json`:
- `graph`: `{ root, repo_name, total_files, total_loc, health_score, health_verdict, entrypoints, reading_order, hotspots, cycles, orphans, files, import_edges, call_edges }`
- `data_flows`: `[ { journey_id, title, trigger, sink_summary, hops: [...] } ]`
- `tutorial`: `{ repo_name, tagline, estimated_minutes, chapters: [...], quizzes: [...] }`
