# MediaVault

A digital asset management (DAM) platform: secure upload, organization,
processing, search and delivery of media files for teams and
organizations.

> **Build status:** functionally complete source tree; verification was
> constrained by the sandbox this project was built in (no network
> access to install SQLAlchemy/psycopg2/redis-py/rq/minio). See
> [PROJECT_REPORT.md](PROJECT_REPORT.md) for exactly what was and was
> not run, and what was verified by alternative means (a real
> PostgreSQL 16 server, a real Redis 7 server, and real Pillow-based
> image processing).

## Architecture

```
app/
  api/            Flask blueprints (routes) — one file per resource
  services/       Business logic, framework-independent where possible
    storage/      Storage backend interface + local filesystem + MinIO implementations
  repositories/   Thin data-access layer over the SQLAlchemy models
  models/         SQLAlchemy ORM models
  jobs/           RQ background job enqueueing + task bodies
  utils/          Pure, dependency-light helpers (validation, checksums,
                  tokens, security) — the most heavily unit-tested layer
migrations/       Alembic migration + an equivalent raw schema.sql
scripts/          Seed data script
tests/
  unit/           Executed in this build (89/89 passing)
  integration/    Written against the full Flask/SQLAlchemy stack;
                  require Postgres + the full dependency set to run
docker/           Dockerfile
docker-compose.yml  api + worker + postgres + redis + minio
openapi.yaml      Full API specification (Swagger/OpenAPI 3.0)
```

### Design principles

- **Storage is an interface**, not a hard dependency on any one
  backend: `app/services/storage/base.py` defines the contract,
  `local_storage.py` (filesystem) and `minio_storage.py` (S3-compatible)
  both implement it. Switching backends is a one-line config change
  (`STORAGE_BACKEND=local|minio`), and the application code never
  imports a concrete backend directly.
- **Workspace isolation is enforced in one place.** Every asset lookup
  goes through `asset_service.get_asset_or_404()`, which treats a
  cross-organization match exactly like "not found" (HTTP 404, never
  403) so an attacker can't even confirm an asset id exists outside
  their own organization.
- **Background processing is idempotent and dedup-guarded.**
  `app/jobs/queue.py` enforces a unique `dedup_key` at the database
  level before enqueueing an RQ job, so two near-simultaneous upload
  requests for the same asset never produce two competing thumbnail
  jobs.
- **Pure logic is kept pure.** Validation, checksums, token generation,
  RBAC permission checks and image processing have no Flask/SQLAlchemy
  import at module level, specifically so they can be unit tested in
  isolation — this is also why most of this project's 89 passing tests
  live there rather than against the full HTTP stack.

## Setup

```bash
cp .env.example .env            # fill in SECRET_KEY and any credentials
docker compose up --build       # api (:5000), worker, postgres, redis, minio (:9001 console)
```

Without Docker, for local development:

```bash
pip install -r requirements.txt
createdb mediavault
psql mediavault < migrations/schema.sql   # or: flask db upgrade, once Alembic migrations are complete
flask --app wsgi run
python worker.py                 # in a second terminal, for background jobs
```

## API examples

Register an organization (the first user becomes its administrator):

```bash
curl -X POST localhost:5000/api/v1/auth/register -H 'Content-Type: application/json' -d '{
  "organization_name": "Acme Media Co", "organization_slug": "acme-media",
  "email": "admin@acme.com", "password": "Password123", "full_name": "Ada Admin"
}'
```

Upload an asset:

```bash
curl -X POST localhost:5000/api/v1/assets \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@photo.jpg"
```

Search assets:

```bash
curl "localhost:5000/api/v1/search/assets?extension=jpg&sort_by=size_bytes&sort_dir=desc" \
  -H "Authorization: Bearer $TOKEN"
```

Create a password-protected, expiring share link:

```bash
curl -X POST localhost:5000/api/v1/assets/$ASSET_ID/share-links \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"ttl_hours": 48, "password": "letmein1", "max_views": 10}'
```

Full endpoint reference: [openapi.yaml](openapi.yaml) (open it at
https://editor.swagger.io/ for an interactive view).

## Roles

| Role | Can |
|---|---|
| `administrator` | everything, plus manage members, API keys, org settings, view audit log |
| `editor` | upload, update, delete/restore assets, manage folders, create/revoke share links |
| `viewer` | view and download assets only |

## Testing

```bash
ruff check .                 # 0 issues
pytest tests/unit -v         # 89/89 passing, no external services required
pytest tests/integration -v  # requires Postgres + full dependency set (see PROJECT_REPORT.md)
```
