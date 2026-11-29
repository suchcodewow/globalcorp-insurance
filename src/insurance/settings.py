"""Configuration from environment variables.

STORAGE_MODE=memory|db, and for db either INSURANCE_DB_CONNECTION (a full libpq connection
string or URL) or the parts PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD (Kubernetes-secret friendly).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from enum import Enum

from psycopg.conninfo import make_conninfo


class StorageMode(Enum):
    MEMORY = "memory"
    DB = "db"


def storage_mode(env: Mapping[str, str] = os.environ) -> StorageMode:
    value = env.get("STORAGE_MODE", "memory").strip().lower()
    if value == "memory":
        return StorageMode.MEMORY
    if value in ("db", "postgres", "postgresql"):
        return StorageMode.DB
    raise ValueError(f"Unknown STORAGE_MODE {value!r}. Use 'memory' or 'db'.")


def connection_string(env: Mapping[str, str] = os.environ) -> str:
    if full := env.get("INSURANCE_DB_CONNECTION"):
        return full
    return make_conninfo(
        host=env.get("PGHOST", "localhost"),
        port=env.get("PGPORT", "5432"),
        dbname=env.get("PGDATABASE", "insurance"),
        user=env.get("PGUSER", "insurance"),
        password=env.get("PGPASSWORD", ""),
        connect_timeout="5",
        application_name="globalcorp-insurance",
    )
