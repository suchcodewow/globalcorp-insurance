from decimal import Decimal

import pytest

from insurance.models import ClaimRequest, ClaimStatus, Policy, PolicyStatus
from insurance.service import normalize_username


def first_policy(service, user="jdoe") -> Policy:
    return service.policies(user)[0]


def test_filing_a_claim_records_it_at_the_top(service):
    policy = first_policy(service)
    result = service.file_claim("jdoe", ClaimRequest(policy_id=policy.id, description="  Cracked windshield ",
                                                     amount=Decimal("450.005")))
    assert result.success, result.message
    assert result.message == f"Claim {result.claim.claim_number} submitted."
    assert result.claim.status is ClaimStatus.SUBMITTED
    assert result.claim.description == "Cracked windshield"
    assert result.claim.amount == Decimal("450.01")
    assert service.claims("jdoe")[0].id == result.claim.id


def test_new_claim_numbers_do_not_collide_with_existing_ones(service):
    policy = first_policy(service)
    for _ in range(25):
        service.file_claim("jdoe", ClaimRequest(policy_id=policy.id, description="x", amount=Decimal(1)))
    numbers = [c.claim_number for c in service.claims("jdoe")]
    assert len(numbers) == len(set(numbers))


@pytest.mark.parametrize(("description", "amount", "message"), [
    ("", Decimal(10), "Describe what happened."),
    ("   ", Decimal(10), "Describe what happened."),
    (None, Decimal(10), "Describe what happened."),
    ("x", None, "Enter an estimated amount greater than zero."),
    ("x", Decimal(0), "Enter an estimated amount greater than zero."),
    ("x", Decimal(-5), "Enter an estimated amount greater than zero."),
    ("x", Decimal("NaN"), "Enter an estimated amount greater than zero."),
    ("x", Decimal("20000000"), "Claims over $10,000,000 must be filed with an agent."),
])
def test_claim_validation(service, description, amount, message):
    policy = first_policy(service)
    result = service.file_claim("jdoe", ClaimRequest(policy_id=policy.id, description=description, amount=amount))
    assert not result.success
    assert result.message == message


def test_unknown_or_other_customers_policy_is_not_found(service):
    alices = first_policy(service, "alice")
    service.policies("jdoe")
    for policy_id in ("missing", alices.id, None):
        result = service.file_claim("jdoe", ClaimRequest(policy_id=policy_id, description="x", amount=Decimal(1)))
        assert result.message == "Policy not found."


def test_lapsed_policy_rejects_claims(service, repo):
    policy = first_policy(service)
    lapsed = policy.model_copy(update={"status": PolicyStatus.LAPSED})
    book = repo._book("jdoe")
    book.policies[0] = lapsed
    result = service.file_claim("jdoe", ClaimRequest(policy_id=policy.id, description="x", amount=Decimal(1)))
    assert result.message == f"Policy {policy.policy_number} has lapsed."


def test_existing_customer_keeps_their_claims(service):
    policy = first_policy(service)
    service.file_claim("jdoe", ClaimRequest(policy_id=policy.id, description="Kept", amount=Decimal(5)))
    assert service.claims("jdoe")[0].description == "Kept"  # later requests must not regenerate


def test_long_descriptions_are_truncated(service):
    policy = first_policy(service)
    result = service.file_claim("jdoe", ClaimRequest(policy_id=policy.id, description="x" * 900, amount=Decimal(1)))
    assert len(result.claim.description) == 500


@pytest.mark.parametrize(("raw", "expected"), [
    ("JDoe", "jdoe"), ("  a.b_c@d-e ", "a.b_c@d-e"), ("bad name", None), ("", None), (None, None),
    ("semi;colon", None), ("a" * 65, None),
])
def test_normalizes_usernames(raw, expected):
    assert normalize_username(raw) == expected
