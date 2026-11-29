import pytest
from fastapi.testclient import TestClient

from insurance.api import create_app

pytestmark = pytest.mark.integration


def test_serves_the_contract_from_postgres(database_url):
    with TestClient(create_app(env={"STORAGE_MODE": "db", "INSURANCE_DB_CONNECTION": database_url})) as client:
        assert client.get("/").json()["storage"] == "db"
        assert client.get("/health/ready").status_code == 200

        policies = client.get("/api/v1/users/db-api-user/policies").json()
        assert policies[0]["type"] == "AUTO"
        assert isinstance(policies[0]["coverageAmount"], float)

        result = client.post("/api/v1/users/db-api-user/claims",
                             json={"policyId": policies[0]["id"], "description": "Hail", "amount": 99.95}).json()
        assert result["success"] is True, result
        assert client.get("/api/v1/users/db-api-user/claims").json()[0]["id"] == result["claim"]["id"]


def test_not_ready_without_a_database():
    env = {"STORAGE_MODE": "db", "INSURANCE_DB_CONNECTION": "postgresql://x:y@127.0.0.1:1/z?connect_timeout=1"}
    with TestClient(create_app(env=env)) as client:
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 503
