"""HTTP tests in memory mode. JSON assertions pin the contract the UI relies on."""

import re


def test_policies_use_contract_field_names_numbers_and_iso_dates(client):
    policy = client.get("/api/v1/users/api-user/policies").json()[0]
    assert set(policy) == {"id", "type", "policyNumber", "insuredItem", "monthlyPremium", "coverageAmount",
                           "deductible", "status", "effectiveDate", "expirationDate"}
    assert policy["type"] == "AUTO"
    assert isinstance(policy["monthlyPremium"], float)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", policy["effectiveDate"])


def test_claims_shape(client):
    claims = client.get("/api/v1/users/claims-user/claims").json()
    client.post("/api/v1/users/claims-user/claims", json={
        "policyId": client.get("/api/v1/users/claims-user/policies").json()[0]["id"],
        "description": "Hail", "amount": 100})
    claim = client.get("/api/v1/users/claims-user/claims").json()[0]
    assert len(client.get("/api/v1/users/claims-user/claims").json()) == len(claims) + 1
    assert set(claim) == {"id", "policyId", "claimNumber", "filedDate", "description", "amount", "status"}
    assert claim["status"] == "SUBMITTED"


def test_file_claim_round_trip(client):
    policy_id = client.get("/api/v1/users/filer/policies").json()[0]["id"]
    response = client.post("/api/v1/users/filer/claims",
                           json={"policyId": policy_id, "description": "Hail damage", "amount": 1200.5})
    body = response.json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["claim"]["amount"] == 1200.5
    assert re.fullmatch(r"Claim CLM-\d{6} submitted\.", body["message"])


def test_business_failures_return_200_with_success_false(client):
    for payload in ({}, {"policyId": "x", "description": "y"}, {"policyId": "x", "description": "y", "amount": None},
                    {"policyId": "x", "description": "y", "amount": "abc"}, {"policyId": "x", "description": "y", "amount": True},
                    {"policyId": "x", "description": "y", "amount": [1]}):
        response = client.post("/api/v1/users/filer/claims", json=payload)
        assert response.status_code == 200
        assert response.json()["success"] is False


def test_usernames_are_case_insensitive(client):
    assert client.get("/api/v1/users/CaseUser/policies").json() == client.get("/api/v1/users/caseuser/policies").json()


def test_invalid_usernames_are_rejected_as_problem_json(client):
    for name in ("bad%20name", "semi;colon", "x" * 65):
        response = client.get(f"/api/v1/users/{name}/policies")
        assert response.status_code == 400
        assert response.headers["content-type"] == "application/problem+json"


def test_health_and_info(client):
    assert client.get("/health/live").status_code == 200
    assert client.get("/health/ready").status_code == 200
    assert client.get("/").json()["service"] == "globalcorp-insurance"


def test_default_app_uses_memory_storage():
    from fastapi.testclient import TestClient

    from insurance.api import create_app

    assert TestClient(create_app(env={})).get("/").json()["storage"] == "memory"
