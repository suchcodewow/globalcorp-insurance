import pytest
from psycopg.conninfo import conninfo_to_dict

from insurance.settings import StorageMode, connection_string, storage_mode


def test_defaults_to_memory():
    assert storage_mode({}) is StorageMode.MEMORY


@pytest.mark.parametrize("value", ["db", "DB", "postgres", "postgresql"])
def test_db_mode_aliases(value):
    assert storage_mode({"STORAGE_MODE": value}) is StorageMode.DB


def test_unknown_mode_fails_fast():
    with pytest.raises(ValueError, match="Unknown STORAGE_MODE"):
        storage_mode({"STORAGE_MODE": "oracle"})


def test_full_connection_string_wins():
    assert connection_string({"INSURANCE_DB_CONNECTION": "postgresql://x/y", "PGHOST": "ignored"}) == "postgresql://x/y"


def test_builds_connection_string_from_parts():
    parts = conninfo_to_dict(connection_string({
        "PGHOST": "pg.globalcorp", "PGPORT": "5433", "PGDATABASE": "ins", "PGUSER": "svc", "PGPASSWORD": "s3cret"}))
    assert parts == {"host": "pg.globalcorp", "port": "5433", "dbname": "ins", "user": "svc", "password": "s3cret",
                     "connect_timeout": "5", "application_name": "globalcorp-insurance"}
