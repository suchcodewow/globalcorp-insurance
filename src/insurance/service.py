"""Business rules. Storage-agnostic: identical in memory and PostgreSQL modes."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from insurance.generator import CENT, CustomerGenerator
from insurance.models import Claim, ClaimRequest, ClaimResult, Policy
from insurance.storage.base import FileStatus, InsuranceRepository, NewClaim

USERNAME = re.compile(r"^[a-z0-9._@-]{1,64}$")
MAX_DESCRIPTION = 500
MAX_AMOUNT = Decimal("10000000")


def normalize_username(raw: str | None) -> str | None:
    """Lower-cases and validates a username from the URL; None if invalid."""
    value = (raw or "").strip().lower()
    return value if USERNAME.fullmatch(value) else None


class InsuranceService:
    def __init__(self, repository: InsuranceRepository, generator: CustomerGenerator) -> None:
        self._repo = repository
        self._generator = generator

    def policies(self, username: str) -> list[Policy]:
        self._repo.ensure_customer(username, self._generator)
        return self._repo.policies(username)

    def claims(self, username: str) -> list[Claim]:
        self._repo.ensure_customer(username, self._generator)
        return self._repo.claims(username)

    def file_claim(self, username: str, request: ClaimRequest) -> ClaimResult:
        description = (request.description or "").strip()
        if not description:
            return ClaimResult.fail("Describe what happened.")
        amount = _to_decimal(request.amount)
        if amount is None or not amount.is_finite() or amount <= 0:
            return ClaimResult.fail("Enter an estimated amount greater than zero.")
        if amount > MAX_AMOUNT:
            return ClaimResult.fail("Claims over $10,000,000 must be filed with an agent.")
        if not request.policy_id:
            return ClaimResult.fail("Policy not found.")

        self._repo.ensure_customer(username, self._generator)
        outcome = self._repo.file_claim(username, NewClaim(
            policy_id=request.policy_id, description=description[:MAX_DESCRIPTION],
            amount=amount.quantize(CENT, rounding=ROUND_HALF_UP), filed_date=self._generator.today()))

        match outcome.status:
            case FileStatus.FILED:
                return ClaimResult(success=True, message=f"Claim {outcome.claim.claim_number} submitted.",
                                   claim=outcome.claim)
            case FileStatus.POLICY_LAPSED:
                return ClaimResult.fail(f"Policy {outcome.policy.policy_number} has lapsed.")
            case _:
                return ClaimResult.fail("Policy not found.")


def _to_decimal(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
