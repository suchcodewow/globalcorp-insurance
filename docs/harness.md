# Harness setup

This repo is host-neutral (no GitHub Actions). Harness can read it through a GitHub connector,
or it can be imported or mirrored into Harness Code.

## Build and deploy pipeline

`.harness/pipelines/insurance.yaml` is a v1 (Harness 3.0) pipeline, `globalcorp-insurance`, with two stages:

| Stage | Runs on | What it does |
|---|---|---|
| Build | Harness Cloud | Secret scan (Gitleaks) and code scan (Semgrep); Test Intelligence (pytest unit tests) and PostgreSQL integration tests (Testcontainers); builds and pushes the image to registry `<project>-globalcorp`; scans it (Trivy, criticals with a fix fail the build); adds SLSA provenance, a keyless Cosign signature and an attested SBOM; packages `chart/insurance` with that image written into `values.yaml` (`image.ref`) and pushes it to `<project>-globalcorp-charts` as version `1.0.<run number>` |
| Deploy | a pod in the delegate's namespace | Verifies the image signature and waits for a manual approval, then a rolling deploy of the org service `insurance` to environment `Dev`, infrastructure `Globalcorp cluster`, namespace `<project>-insurance`, and a smoke test from inside the cluster. Rolls back on failure |

`<project>` is the project identifier in lower case with `_` turned into `-`, so the attendee project
`jauntybadger` builds into `jauntybadger-globalcorp` and deploys into `jauntybadger-insurance`. The pipeline
has no hard-coded org or project, so the same file works in every workshop project.

It relies on org-level pieces (cluster connector, chart connector, environment, infrastructure, service)
and on the project's two registries, which `globalcorp-platform/scripts/harness-bootstrap.sh` creates.
`globalcorp-platform/docs/harness.md` lists them all.

Other Harness files: `.ticonfig.yaml` (paths Test Intelligence ignores) and the `Dockerfile`.

Add Push and Pull Request webhook triggers. Test Intelligence needs the PR opened and PR merged events.

Notes:
- The Test step runs only `tests/unit`, which needs no Docker, so TI selection is clean. Tests are
  split by area (`test_seeds`, `test_generator`, `test_service`, `test_memory_repository`, `test_api`,
  `test_settings`).
- pytest is pinned to 9.0.2, the newest version TI supports. Keep it there until Harness
  raises the limit.
- TI does not support Python virtual environments. The Test step installs dependencies straight
  into its own `python:3.13-slim` container, then runs pytest. Don't "optimize" it into a venv.
- JUnit XML lands in `results/`.
- The integration-test step needs a Docker daemon (Harness Cloud Linux VMs provide one). On a
  Kubernetes build farm, either add a Docker-in-Docker background step or drop that step.

## Database DevOps (PostgreSQL)

The schema is owned by Liquibase, not the application:

- Changelog: `db/changelog/changelog.yaml` (includes `changes/*.sql`)
- Every changeset has a `--rollback`, so Harness can roll back schema changes.
- The service's readiness probe fails until the changelog is applied, so the Deploy stage waits for it.

Setup:
1. Database schema: point it at this repo and `db/changelog/changelog.yaml`.
2. Database instance: a JDBC connector with URL `jdbc:postgresql://<host>:5432/insurance` and the
   `insurance` user. Inside the cluster that's `jdbc:postgresql://globalcorp-postgres:5432/insurance`.
3. In the deploy pipeline, apply the schema before rolling out the insurance service.

Readiness also flips back to 503 if the schema is rolled back while the service runs, so Kubernetes
stops sending traffic to the service until the schema is back.

## Deploy

The chart the Deploy stage installs already names the exact image, so the stage takes no values from
the pipeline. Plain `helm install` still works: `image.ref` is empty by default and the chart falls back
to `image.repository:image.tag`.

The pipeline deploys in-memory storage. `storage.mode=db` needs PostgreSQL and the password secret
(`globalcorp-insurance-db`, key `password`) in the `<project>-insurance` namespace, which the pipeline doesn't
create yet.
