# PROJECT_REPORT.md — MediaVault

## Environment

Built in a cloud sandbox with no outbound network access (pip/PyPI
unreachable — confirmed via DNS resolution failure against
`pypi.org`), then pushed to the portfolio folder via the device
bridge (no local shell on the target machine this session, only file
staging/commit). Available locally in the sandbox: Python 3.13, Flask
3.1, Pillow 13, PyJWT 2.15, pytest 9.1, ruff, a real PostgreSQL 16
server and client, a real Redis 7 server/CLI, and the `docker`/`docker
compose` CLIs (no Docker daemon). **Not** installed and not
installable (no network): SQLAlchemy, Flask-SQLAlchemy, Flask-Migrate,
Flask-Limiter, psycopg2, Alembic, redis-py, rq, minio, boto3, fakeredis.

## What was actually verified (ran for real)

- **Lint:** `ruff check .` — 0 issues across all 75 Python files.
- **Syntax:** every `.py` file compiles cleanly (`py_compile`, 0 errors).
- **Unit tests:** `pytest tests/unit` — **89/89 passed**, 0 skipped,
  covering: upload validation (extension/MIME/size allow-lists),
  filename sanitization against path traversal (including a
  Windows-style `..\` attempt, and a bug this testing caught and fixed
  — see below), checksum computation and duplicate-detection logic,
  share-link token/expiry generation, password hashing and JWT
  issue/decode (including wrong-secret and expired-token rejection),
  RBAC permission matrix for all three roles, storage-quota arithmetic,
  search sort-field allow-listing, and the local filesystem storage
  backend (put/get/delete/exists/size, overwrite, path-traversal
  rejection, presigned-URL signing and tamper/expiry rejection).
- **Real image processing (Pillow):** generated actual JPEG thumbnails
  (small/medium/large) from a real 2000×1333 generated test image,
  verified correct bounding-box sizing and aspect-ratio preservation,
  verified RGBA→RGB conversion for PNG input, and verified metadata
  extraction (width/height/format) against the real file. Output
  files committed under `sample_output/thumb_*.jpg`.
- **Real filesystem storage backend:** ran a full
  put → exists → size → get (with checksum-verified integrity) →
  presigned-URL generate → delete cycle against the real filesystem,
  not mocks.
- **Real PostgreSQL 16 server:** started the server, applied
  `migrations/schema.sql` (the exact DDL equivalent of the SQLAlchemy
  models) with 0 errors, then ran `sample_output/seed_and_verify.sql`
  (output captured in `sample_output/schema_verification.log`), which
  for real: inserted two organizations and three users; confirmed the
  `role` CHECK constraint rejects an invalid role; confirmed the
  unique constraint on `assets.storage_key` rejects a duplicate;
  confirmed the organization-scoped duplicate-checksum query returns
  the right row; confirmed a cross-organization query for the same
  asset id returns zero rows (the actual mechanism behind the API's
  "404, never 403" cross-org isolation); confirmed the unique
  `dedup_key` on `processing_jobs` rejects a second enqueue for the
  same asset+job-type (the actual mechanism behind background-job
  duplicate-processing prevention); confirmed the per-organization
  `uq_tag_org_name` constraint rejects a duplicate tag name within an
  org but allows the same name in a different org; and confirmed
  `ON DELETE CASCADE` actually removes a deleted organization's users.
- **Real Redis 7 server:** PING, SET/GET round-trip, LPUSH/RPOP (the
  primitive RQ's queue is built on), and an INCR+EXPIRE/TTL sequence
  (the primitive rate limiting is built on).
- **Config validity:** `openapi.yaml` parses as valid YAML with 26
  documented paths; `docker compose config` resolves the full
  `docker-compose.yml` (api, worker, postgres, redis, minio services)
  with 0 errors.

## A real bug this testing caught and fixed

While writing `tests/unit/test_local_storage.py`, the test for
rejecting a `../escape.bin` storage key expected a `StorageError`, but
`LocalStorageBackend._resolve()` was letting the validators module's
`ValidationError` propagate unwrapped — a caller of the `StorageBackend`
interface that only catches `StorageError` would have missed a path
traversal attempt. Fixed by catching `ValidationError` in `_resolve()`
and re-raising it as `StorageError`. Separately, `sanitize_filename()`
only treated `/` as a path separator (via `os.path.basename`), so a
Windows-style `..\windows\system32\evil.exe` filename was not
fully stripped of its directory component on a POSIX host; fixed by
normalizing backslashes to forward slashes before calling
`os.path.basename`.

## What was written but never executed, and why

The core of the stack — **Flask-SQLAlchemy, SQLAlchemy, psycopg2,
Flask-Migrate, Alembic, redis-py, RQ, MinIO, Flask-Limiter** — could
not be installed (no network access to PyPI in this sandbox), so:

- **Every SQLAlchemy model** (`app/models/`), **every service that
  touches the database** (`asset_service`, `auth_service`,
  `audit_service`, the DB-touching halves of `sharing_service` and
  `storage_quota_service`), **every repository**, **every API
  blueprint**, **the app factory's extension wiring**, and
  **`worker.py`** have never been imported successfully, let alone run
  against a live request. They are syntactically valid (py_compile,
  ruff) and were written directly against the schema that *was*
  verified via psql (`migrations/schema.sql`), but the ORM mapping
  itself, Flask request/response cycle, JWT-to-request-context wiring,
  and RQ job dispatch are unverified.
- **`tests/integration/`** (auth, assets, org isolation, search,
  sharing, jobs, storage limits, unauthorized access, error handling —
  all the categories the spec asked for) is written as a full,
  realistic test suite against the Flask test client, but
  `tests/integration/conftest.py` opens with
  `pytest.importorskip("flask_sqlalchemy", ...)`, so the entire
  package is **skipped**, not run, in this environment. Running
  `pytest tests/` here reports `89 passed, 1 skipped` — the "1" is the
  whole integration package being skipped as a unit.
- **`migrations/versions/0001_initial.py`** is hand-written in
  standard Alembic format but has never been run through `alembic
  upgrade head` (Alembic isn't installed); it documents only the first
  two tables as a worked example and explicitly says a real deployment
  should regenerate it with `flask db migrate` once the dependencies
  are installed. `migrations/schema.sql` is the complete, verified
  schema.
- **`app/services/storage/minio_storage.py`** requires the `minio`
  package and a reachable MinIO/S3 endpoint, neither available here.
  It implements the exact same `StorageBackend` interface as
  `local_storage.py` (which *is* tested), so the contract it must
  satisfy is pinned down even though this specific implementation is
  unverified.
- **`docker-compose.yml` services** (postgres, redis, minio, api,
  worker) have never actually been brought up together — no Docker
  daemon in this sandbox (`docker info` fails: "no such file or
  directory" for the daemon socket). Config validity was confirmed via
  `docker compose config`.
- **`scripts/seed_data.py`** (the Python/SQLAlchemy seed script
  referenced in the README) is unexecuted for the same reason;
  `sample_output/seed_and_verify.sql` is the real, executed
  equivalent against raw SQL.

## Recommended next steps for the user

1. On a machine with PyPI access: `pip install -r requirements.txt`,
   then `pytest tests/integration -v` to get a first real signal on
   the Flask/SQLAlchemy layer.
2. Run `flask db migrate` once dependencies are installed to regenerate
   `migrations/versions/0001_initial.py` completely and accurately from
   the models (the current file is a partial, illustrative hand-translation).
3. `docker compose up --build` to verify the full stack (including the
   as-yet-untested MinIO backend) end-to-end.

## Deliverables checklist

| Item | Status |
|---|---|
| Source code (all modules) | Delivered, 0 syntax errors, ruff clean |
| Database schema + migrations | `schema.sql` verified via psql; Alembic migration hand-written, unexecuted |
| Seed data | Script written (SQLAlchemy, unexecuted); raw-SQL equivalent executed for real |
| Automated tests | 89/89 unit tests passing for real; full integration suite written, skipped (deps unavailable) |
| OpenAPI documentation | `openapi.yaml`, validated as parseable YAML, 26 paths |
| README | Delivered |
| `.env.example` | Delivered |
| Docker configuration | Delivered; `docker compose config` validates; daemon unavailable to build/run |
| `PROJECT_REPORT.md` | This file |
| ZIP backup | Delivered alongside the project folder |
