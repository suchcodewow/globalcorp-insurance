# globalcorp-insurance

Insurance service for the Globalcorp demo estate: policies and claims.
The `globalcorp-heritage` UI calls it when `INSURANCE_MODE=http`.

- **Stack:** Python 3.13, FastAPI, psycopg 3 with a connection pool
- **Storage:** in-memory (default) or **PostgreSQL 17**, chosen with `STORAGE_MODE`
- **Schema:** a Liquibase changelog in [`db/changelog`](db/changelog), applied by Harness Database DevOps
- **Tests:** pytest **9.0.2**, the newest version Harness Test Intelligence supports (don't bump it).
  Unit tests for TI (which doesn't support venvs in CI), plus PostgreSQL integration tests (Testcontainers)
- **Image:** `python:3.13-slim`, non-root UID 10001, runs with a read-only root filesystem; uses ~45 MiB at runtime

## Quick start

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt -e ".[dev]"
.venv/bin/uvicorn --factory insurance.api:app --port 8082   # in-memory
.venv/bin/pytest                                           # unit tests (no Docker)
.venv/bin/pytest tests/integration                         # real PostgreSQL via Docker
docker compose up --build                                  # PostgreSQL + Liquibase + API on :8082
```

Then try `curl localhost:8082/api/v1/users/jdoe/policies`.

## API

Implements the insurance section of the shared
[API contract](https://github.com/suchcodewow/globalcorp-heritage/blob/main/docs/api-contracts.md):

| Method | Path |
|---|---|
| GET | `/api/v1/users/{username}/policies` |
| GET | `/api/v1/users/{username}/claims` |
| POST | `/api/v1/users/{username}/claims` |
| GET | `/health/live`, `/health/ready` |

An unknown username is created on first request. Policies (auto, home or renters, and
sometimes life and pet) and a claims history are generated from a seed derived from the
username, so a user always starts with the same data. Historic claims always match their
policy type and never target life policies.

Invalid claim input (missing description, a non-numeric or non-positive amount, an unknown or
lapsed policy) returns **200** with `success: false` and a friendly message, as the contract requires.

## Configuration

| Env var | Default | Purpose |
|---|---|---|
| `STORAGE_MODE` | `memory` | `memory` or `db` |
| `INSURANCE_DB_CONNECTION` | | Full libpq connection string or URL (overrides the parts below) |
| `PGHOST` / `PGPORT` | `localhost` / `5432` | |
| `PGDATABASE` / `PGUSER` | `insurance` / `insurance` | |
| `PGPASSWORD` | | Use a Kubernetes secret (see `chart/insurance/values.yaml`) |

In `db` mode the service starts even if PostgreSQL is down. `/health/ready` returns 503 until
the database is reachable **and** the changelog is applied, and goes back to 503 if the schema
is rolled back. The service never creates or alters tables itself.

## Schema changes

1. Add a new file under `db/changelog/changes/` (Liquibase formatted SQL, with a `--rollback`).
2. Include it at the end of `db/changelog/changelog.yaml`.
3. Never edit a changeset that has already been applied.

## Dependencies

Direct dependencies are pinned in `pyproject.toml`. Every transitive version is pinned in
`requirements.txt`, which the image installs and SCA scanners read. To bump one, change both
and regenerate `requirements.txt` as described in its header.

## Layout

```
src/insurance/
  models.py        API models (camelCase JSON, money as numbers)
  seeds.py         seed derivation shared by all Globalcorp services
  generator.py     deterministic customer generator
  service.py       business rules
  storage/         repository protocol + memory and PostgreSQL implementations
  api.py           FastAPI app, health checks
  settings.py      environment configuration
db/changelog/      Liquibase changelog (PostgreSQL)
tests/unit/        Test Intelligence suite
tests/integration/ PostgreSQL tests (Testcontainers)
chart/insurance/   Helm chart
.harness/          Harness pipeline YAML
```
