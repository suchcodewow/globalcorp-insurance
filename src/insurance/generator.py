"""Generates a believable insurance customer from a username.

Deterministic: the same username and "today" always produce the same policies and claims
(``random.Random`` with an integer seed is stable across Python versions).
"""

from __future__ import annotations

import random
import uuid
from collections.abc import Callable
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from insurance import seeds
from insurance.models import Claim, ClaimStatus, GeneratedCustomer, Policy, PolicyStatus, PolicyType

# (model, first model year) so we never insure a car before it existed.
VEHICLES = (("Subaru Outback", 2015), ("Toyota RAV4", 2015), ("Honda Civic", 2015), ("Ford F-150", 2015),
            ("Tesla Model 3", 2017), ("Mazda CX-5", 2015), ("Hyundai Ioniq 5", 2022), ("Jeep Wrangler", 2015))
LATEST_MODEL_YEAR_OFFSET = 1  # next year's models are on sale
PETS = ("Labrador Retriever", "Tabby cat", "Beagle", "Golden Retriever", "Siamese cat")
STREETS = ("Maple Ave", "Oak St", "Cedar Ln", "Harbor Rd", "Willow Way", "Summit Dr", "Lakeview Blvd")

# Historic claim reasons by policy type, so every claim makes sense for its policy.
CLAIM_REASONS: dict[PolicyType, tuple[str, ...]] = {
    PolicyType.AUTO: ("Windshield chip repair", "Rear bumper damage in parking lot",
                      "Minor collision at intersection", "Hail damage to hood"),
    PolicyType.HOME: ("Water damage from burst pipe", "Hail damage to roof", "Fallen tree limb on fence"),
    PolicyType.RENTERS: ("Stolen bicycle from storage room", "Water damage from upstairs unit"),
    PolicyType.PET: ("Veterinary visit - ear infection", "Emergency visit - swallowed toy"),
}
HISTORIC_STATUSES = (ClaimStatus.PAID, ClaimStatus.PAID, ClaimStatus.APPROVED, ClaimStatus.IN_REVIEW, ClaimStatus.DENIED)

CENT = Decimal("0.01")


def money(value: float) -> Decimal:
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


class CustomerGenerator:
    def __init__(self, today: Callable[[], date] = date.today) -> None:
        self._today = today

    def today(self) -> date:
        return self._today()

    def generate(self, username: str) -> GeneratedCustomer:
        rnd = random.Random(seeds.for_user(username))
        today = self.today()
        policies: list[Policy] = []

        for _ in range(1 + rnd.randrange(2)):
            model, first_year = rnd.choice(VEHICLES)
            latest = today.year + LATEST_MODEL_YEAR_OFFSET
            car = f"{first_year + rnd.randrange(latest - first_year + 1)} {model}"
            policies.append(self._policy(rnd, today, PolicyType.AUTO, car, (60, 220), (50_000, 300_000), 500))
        address = f"{100 + rnd.randrange(9_800)} {rnd.choice(STREETS)}"
        if rnd.random() < 0.5:
            policies.append(self._policy(rnd, today, PolicyType.HOME, address, (90, 260), (250_000, 900_000), 1_000))
        else:
            policies.append(self._policy(rnd, today, PolicyType.RENTERS, f"{address}, Apt {1 + rnd.randrange(40)}",
                                         (12, 35), (20_000, 60_000), 250))
        if rnd.random() < 0.60:
            policies.append(self._policy(rnd, today, PolicyType.LIFE, "Term life - 20 year",
                                         (25, 120), (250_000, 1_500_000), 0))
        if rnd.random() < 0.35:
            policies.append(self._policy(rnd, today, PolicyType.PET, rnd.choice(PETS), (25, 70), (5_000, 15_000), 250))

        claimable = [p for p in policies if p.type is not PolicyType.LIFE]
        claims: list[Claim] = []
        used_numbers: set[str] = set()
        for _ in range(rnd.randrange(4)):
            policy = rnd.choice(claimable)
            number = unique_claim_number(rnd, used_numbers)
            claims.append(Claim(
                id=_uuid(rnd), policy_id=policy.id, claim_number=number,
                filed_date=today - timedelta(days=10 + rnd.randrange(700)),
                description=rnd.choice(CLAIM_REASONS[policy.type]),
                amount=money(150 + rnd.random() * 8_850), status=rnd.choice(HISTORIC_STATUSES)))
        claims.sort(key=lambda c: c.filed_date)  # oldest first, so "newest first" = reverse insertion
        return GeneratedCustomer(policies=tuple(policies), claims=tuple(claims))

    @staticmethod
    def _policy(rnd: random.Random, today: date, kind: PolicyType, item: str,
                premium: tuple[int, int], coverage: tuple[int, int], deductible: int) -> Policy:
        effective = today - timedelta(days=rnd.randrange(330))
        years = 20 if kind is PolicyType.LIFE else 1
        try:
            expires = effective.replace(year=effective.year + years)
        except ValueError:  # Feb 29
            expires = effective.replace(year=effective.year + years, day=28)
        status = PolicyStatus.PENDING_RENEWAL if expires < today + timedelta(days=30) else PolicyStatus.ACTIVE
        cover = (coverage[0] + rnd.randrange(coverage[1] - coverage[0])) // 1000 * 1000
        return Policy(
            id=_uuid(rnd), type=kind, policy_number=f"{kind.value[0]}-{10_000_000 + rnd.randrange(89_999_999)}",
            insured_item=item, monthly_premium=money(premium[0] + rnd.random() * (premium[1] - premium[0])),
            coverage_amount=Decimal(cover).quantize(CENT), deductible=Decimal(deductible).quantize(CENT),
            status=status, effective_date=effective, expiration_date=expires)


def unique_claim_number(rnd: random.Random, used: set[str]) -> str:
    while True:
        number = f"CLM-{100_000 + rnd.randrange(900_000)}"
        if number not in used:
            used.add(number)
            return number


def _uuid(rnd: random.Random) -> str:
    return str(uuid.UUID(int=rnd.getrandbits(128)))
