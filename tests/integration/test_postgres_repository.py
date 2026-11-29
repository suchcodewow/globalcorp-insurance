import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from psycopg_pool import ConnectionPool

from insurance.storage.base import FileStatus, NewClaim
from insurance.storage.memory import InMemoryInsuranceRepository
from insurance.storage.postgres import PostgresInsuranceRepository
from tests.integration.conftest import TODAY

pytestmark = pytest.mark.integration


def new_user() -> str:
    return "it-" + uuid.uuid4().hex[:12]


def test_stores_exactly_what_the_generator_produces(repo, generator):
    user = new_user()
    repo.ensure_customer(user, generator)
    expected = generator.generate(user)
    assert repo.policies(user) == list(expected.policies)
    assert sorted(repo.claims(user), key=lambda c: c.id) == sorted(expected.claims, key=lambda c: c.id)


def test_ordering_matches_the_in_memory_store(repo, generator):
    user = new_user()
    memory = InMemoryInsuranceRepository()
    for store in (memory, repo):
        store.ensure_customer(user, generator)
        policy = store.policies(user)[0]
        for i in range(3):
            store.file_claim(user, NewClaim(policy.id, f"same-day-{i}", Decimal(1), TODAY))
    strip = lambda claims: [(c.description, c.filed_date) for c in claims]  # noqa: E731 - ids/numbers differ
    assert strip(repo.claims(user)) == strip(memory.claims(user))


def test_concurrent_first_requests_create_the_customer_once(repo, generator):
    user = new_user()
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: repo.ensure_customer(user, generator), range(16)))
    assert len(repo.policies(user)) == len(generator.generate(user).policies)


def test_file_claim_persists(repo, generator):
    user = new_user()
    repo.ensure_customer(user, generator)
    policy = repo.policies(user)[0]
    outcome = repo.file_claim(user, NewClaim(policy.id, "Hail", Decimal("1200.50"), TODAY))
    assert outcome.status is FileStatus.FILED
    assert repo.claims(user)[0] == outcome.claim


def test_concurrent_claims_all_land_with_unique_numbers(repo, generator):
    user = new_user()
    repo.ensure_customer(user, generator)
    policy = repo.policies(user)[0]
    before = len(repo.claims(user))
    with ThreadPoolExecutor(8) as pool:
        outcomes = list(pool.map(lambda i: repo.file_claim(user, NewClaim(policy.id, f"c{i}", Decimal(1), TODAY)),
                                 range(30)))
    assert all(o.status is FileStatus.FILED for o in outcomes)
    claims = repo.claims(user)
    assert len(claims) == before + 30
    assert len({c.claim_number for c in claims}) == len(claims)


@pytest.mark.parametrize("bad_id", ["missing", "", "'; DROP TABLE claims; --", str(uuid.uuid4())])
def test_malformed_or_unknown_policy_ids_are_not_found(repo, generator, bad_id):
    user = new_user()
    repo.ensure_customer(user, generator)
    assert repo.file_claim(user, NewClaim(bad_id, "x", Decimal(1), TODAY)).status is FileStatus.POLICY_NOT_FOUND


def test_cannot_claim_against_another_customers_policy(repo, generator):
    owner, intruder = new_user(), new_user()
    repo.ensure_customer(owner, generator)
    repo.ensure_customer(intruder, generator)
    victim = repo.policies(owner)[0]
    assert repo.file_claim(intruder, NewClaim(victim.id, "x", Decimal(1), TODAY)).status is FileStatus.POLICY_NOT_FOUND


def test_lapsed_policy_rejects_claims(repo, generator, pool):
    user = new_user()
    repo.ensure_customer(user, generator)
    policy = repo.policies(user)[0]
    with pool.connection() as conn:
        conn.execute("UPDATE policies SET status = 'LAPSED' WHERE id = %s", (policy.id,))
    assert repo.file_claim(user, NewClaim(policy.id, "x", Decimal(1), TODAY)).status is FileStatus.POLICY_LAPSED


def test_ready_when_schema_is_applied(repo):
    assert repo.is_ready()


def test_not_ready_when_database_is_unreachable():
    with ConnectionPool("postgresql://x:y@127.0.0.1:1/z?connect_timeout=1", min_size=0, max_size=1, open=True) as bad:
        assert not PostgresInsuranceRepository(bad).is_ready()
