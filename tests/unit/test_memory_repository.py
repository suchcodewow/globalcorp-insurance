from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from insurance.storage.base import FileStatus, NewClaim
from tests.unit.conftest import TODAY


def test_concurrent_first_requests_generate_once_and_never_regenerate(repo, generator):
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda _: repo.ensure_customer("racer", generator), range(64)))
    policy = repo.policies("racer")[0]
    outcome = repo.file_claim("racer", NewClaim(policy.id, "kept", Decimal(1), TODAY))
    assert outcome.status is FileStatus.FILED

    with ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda _: repo.ensure_customer("racer", generator), range(64)))
    assert repo.claims("racer")[0].id == outcome.claim.id


def test_concurrent_claims_are_all_recorded_with_unique_numbers(repo, generator):
    repo.ensure_customer("busy", generator)
    policy = repo.policies("busy")[0]
    before = len(repo.claims("busy"))
    with ThreadPoolExecutor(8) as pool:
        outcomes = list(pool.map(lambda i: repo.file_claim("busy", NewClaim(policy.id, f"c{i}", Decimal(1), TODAY)),
                                 range(40)))
    assert all(o.status is FileStatus.FILED for o in outcomes)
    claims = repo.claims("busy")
    assert len(claims) == before + 40
    assert len({c.claim_number for c in claims}) == len(claims)


def test_same_day_claims_list_newest_first(repo, generator):
    repo.ensure_customer("order", generator)
    policy = repo.policies("order")[0]
    first = repo.file_claim("order", NewClaim(policy.id, "first", Decimal(1), TODAY)).claim
    second = repo.file_claim("order", NewClaim(policy.id, "second", Decimal(1), TODAY)).claim
    assert [c.id for c in repo.claims("order")[:2]] == [second.id, first.id]


def test_reading_an_unknown_customer_is_a_programming_error(repo):
    with pytest.raises(LookupError):
        repo.policies("ghost")
