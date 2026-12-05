# Layer Classification & Data-Flow Heuristics

## Architectural Layers

Files are assigned to one of eight layers in priority order:

1. `test`: Paths under `tests/`, `__tests__/`, `spec/`, or filenames starting with `test_` / ending with `.test.*` or `.spec.*`.
2. `config`: Settings, constants, `.json`/`.toml`/`.yaml` manifests, or files under `config/` / `infra/`.
3. `entrypoint`: `main`, `cli`, `app`, `server`, `index`, `wsgi`, `asgi`, `__main__`, or files containing `if __name__ == "__main__"`.
4. `ui`: `.tsx`/`.jsx`/`.vue`/`.svelte` files or paths under `components/`, `pages/`, `views/`, `frontend/`.
5. `api`: Paths under `routes/`, `api/`, `controllers/`, `handlers/`, or route decorator patterns (`@app.get`, `@router.post`, `app.post(`).
6. `data`: `.sql` files, paths under `db/`, `data/`, `models/`, `store/`, `repositories/`, or persistence calls (`sqlite3`, `sqlalchemy`, `INSERT INTO`, `prisma.`).
7. `service`: Paths under `services/`, `core/`, `domain/`, `engine/`, or business-logic modules.
8. `utility`: Paths under `utils/`, `helpers/`, `common/`, `shared/`, or formatter/logger modules.

## Health Score (0–100)

Starts at 100 and deducts points for:
- Circular dependency loops (`-12` per cycle, capped at `-30`)
- High orphan-file ratio (capped at `-20`)
- Oversized "god" modules with `fan_out >= 15` or `LOC >= 800` (`-5` each, capped at `-20`)
