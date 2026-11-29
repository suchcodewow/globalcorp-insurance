# Harness setup

This repo is host-neutral (no GitHub Actions). Harness can read it through a GitHub connector,
or it can be imported or mirrored into Harness Code.

## CI

| File | Purpose |
|---|---|
| `.harness/pipelines/insurance-ci.yaml` | install, Test Intelligence (unit tests), PostgreSQL integration tests, then build and push |
| `.ticonfig.yaml` | Paths Test Intelligence ignores |
| `Dockerfile` | Self-contained multi-stage build |

1. Create a Git connector for `suchcodewow/globalcorp-insurance` (or use Harness Code).
2. Create a Docker Registry connector for `ghcr.io` with `write:packages`.
3. Replace the `REPLACE_ME_*` values and import the pipeline from Git.
4. Add Push and Pull Request webhook triggers. TI needs the PR opened and PR merged events.

Notes:
- The Test step runs only `tests/unit`, which needs no Docker, so TI selection is clean. Tests are
  split by area (`test_seeds`, `test_generator`, `test_service`, `test_memory_repository`, `test_api`,
  `test_settings`).
- **pytest is pinned to 9.0.2**, the newest version TI supports. Keep it there until Harness
  raises the limit.
- **TI does not support Python virtual environments.** The Test step installs dependencies straight
  into its own `python:3.13-slim` container, then runs pytest. Don't "optimize" it into a venv.
- JUnit XML lands in `results/`.
- The integration-test step needs a Docker daemon (Harness Cloud Linux VMs provide one). On a
  Kubernetes build farm, either add a Docker-in-Docker background step or drop that step.

## Database DevOps (PostgreSQL)

The schema is owned by Liquibase, not the application:

- Changelog: `db/changelog/changelog.yaml` (includes `changes/*.sql`)
- Every changeset has a `--rollback`, so Harness can roll back schema changes.
- The service's readiness probe fails until the changelog is applied, so CD naturally waits.

Setup:
1. **Database schema:** point it at this repo and `db/changelog/changelog.yaml`.
2. **Database instance:** a JDBC connector with URL `jdbc:postgresql://<host>:5432/insurance` and the
   `insurance` user. Inside the cluster that's `jdbc:postgresql://globalcorp-postgres:5432/insurance`.
3. In the deploy pipeline, apply the schema **before** rolling out the insurance service.

Readiness also flips back to 503 if the schema is rolled back while the service runs, which shows
Harness's rollback and Kubernetes traffic management working together.

## CD

Use `chart/insurance` as a Helm service. Override `image.repository` and `image.tag` from the
artifact, and set `storage.mode=db` with the PostgreSQL password in a secret
(`globalcorp-insurance-db`, key `password`) to run against PostgreSQL.
