"""One PostgreSQL 17 container for the run, with the real Liquibase changelog SQL applied.

Requires Docker. Run with:  pytest tests/integration
"""

import os
from datetime import date
from pathlib import Path

import psycopg
import pytest
from psycopg_pool import ConnectionPool

# Testcontainers mounts the Docker socket into its cleanup container. With Colima or Docker
# Desktop, DOCKER_HOST points at a host-side path the VM can't mount; the in-VM path is the
# standard one (and is also correct on a plain Linux build machine).
os.environ.setdefault("TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE", "/var/run/docker.sock")

try:  # testcontainers >= 4.15 moved community modules
    from testcontainers.community.postgres import PostgresContainer
except ImportError:  # pragma: no cover
    from testcontainers.postgres import PostgresContainer

from insurance.generator import CustomerGenerator
from insurance.storage.postgres import PostgresInsuranceRepository

CHANGES = Path(__file__).resolve().parents[2] / "db" / "changelog" / "changes"
TODAY = date(2026, 6, 15)


@pytest.fixture(scope="session")
def database_url():
    with PostgresContainer("postgres:17-alpine", username="insurance", password="insurance-test",
                           dbname="insurance", driver=None) as pg:
        url = pg.get_connection_url()
        with psycopg.connect(url, autocommit=True) as conn:
            for change in sorted(CHANGES.glob("*.sql")):
                conn.execute(change.read_text())  # "--" lines are plain SQL comments in PostgreSQL
        yield url


@pytest.fixture
def pool(database_url):
    with ConnectionPool(database_url, min_size=1, max_size=8) as p:
        yield p


@pytest.fixture
def repo(pool) -> PostgresInsuranceRepository:
    return PostgresInsuranceRepository(pool)


@pytest.fixture
def generator() -> CustomerGenerator:
    return CustomerGenerator(today=lambda: TODAY)
