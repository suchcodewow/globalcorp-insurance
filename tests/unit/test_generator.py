import re
from decimal import Decimal

import pytest

from insurance.generator import CLAIM_REASONS, VEHICLES, CustomerGenerator
from insurance.models import PolicyStatus, PolicyType
from tests.unit.conftest import TODAY

USERS = ["a", "b", "c", "d", "e", "f", "g", "h", "jdoe", "zz-top"]


def test_same_username_always_generates_the_same_customer(generator):
    assert generator.generate("jdoe") == CustomerGenerator(today=lambda: TODAY).generate("jdoe")


def test_different_usernames_get_different_customers(generator):
    assert generator.generate("alice") != generator.generate("bob")


@pytest.mark.parametrize("user", USERS)
def test_every_customer_has_auto_and_a_home_or_renters_policy(generator, user):
    types = [p.type for p in generator.generate(user).policies]
    assert types[0] is PolicyType.AUTO
    assert PolicyType.HOME in types or PolicyType.RENTERS in types


@pytest.mark.parametrize("user", USERS)
def test_policies_have_sane_terms(generator, user):
    for p in generator.generate(user).policies:
        assert p.expiration_date > p.effective_date
        assert p.effective_date <= TODAY
        assert p.monthly_premium > 0 and p.coverage_amount > 0 and p.deductible >= 0
        assert p.status in (PolicyStatus.ACTIVE, PolicyStatus.PENDING_RENEWAL)
        assert re.fullmatch(rf"{p.type.value[0]}-\d{{8}}", p.policy_number)


@pytest.mark.parametrize("user", USERS)
def test_claims_match_their_policy_type_and_never_target_life(generator, user):
    customer = generator.generate(user)
    by_id = {p.id: p for p in customer.policies}
    for claim in customer.claims:
        policy = by_id[claim.policy_id]
        assert policy.type is not PolicyType.LIFE
        assert claim.description in CLAIM_REASONS[policy.type]
        assert claim.filed_date < TODAY


@pytest.mark.parametrize("user", USERS)
def test_vehicles_are_never_older_than_their_first_model_year(generator, user):
    first_years = dict(VEHICLES)
    for p in generator.generate(user).policies:
        if p.type is PolicyType.AUTO:
            year, model = p.insured_item.split(" ", 1)
            assert first_years[model] <= int(year) <= TODAY.year + 1


def test_ids_and_claim_numbers_are_unique(generator):
    for user in USERS:
        c = generator.generate(user)
        ids = [p.id for p in c.policies] + [x.id for x in c.claims]
        assert len(ids) == len(set(ids))
        assert len({x.claim_number for x in c.claims}) == len(c.claims)


def test_money_has_two_decimal_places(generator):
    for user in USERS:
        c = generator.generate(user)
        amounts = [p.monthly_premium for p in c.policies] + [x.amount for x in c.claims]
        assert all(a == a.quantize(Decimal("0.01")) for a in amounts)
