from datetime import date

import pytest
from fastapi.testclient import TestClient

from insurance.api import create_app
from insurance.generator import CustomerGenerator
from insurance.service import InsuranceService
from insurance.storage.memory import InMemoryInsuranceRepository

TODAY = date(2026, 6, 15)


@pytest.fixture
def generator() -> CustomerGenerator:
    """Frozen clock so generated data is fully deterministic."""
    return CustomerGenerator(today=lambda: TODAY)


@pytest.fixture
def repo() -> InMemoryInsuranceRepository:
    return InMemoryInsuranceRepository()


@pytest.fixture
def service(repo, generator) -> InsuranceService:
    return InsuranceService(repo, generator)


@pytest.fixture
def client(generator) -> TestClient:
    return TestClient(create_app(repository=InMemoryInsuranceRepository(), generator=generator))
