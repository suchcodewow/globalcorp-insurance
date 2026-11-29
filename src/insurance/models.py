"""API models. Field names and shapes follow globalcorp-heritage/docs/api-contracts.md."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel

# Contract: money is a JSON number, not a string (pydantic's default for Decimal).
Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]


class PolicyType(StrEnum):
    AUTO = "AUTO"
    HOME = "HOME"
    RENTERS = "RENTERS"
    LIFE = "LIFE"
    PET = "PET"


class PolicyStatus(StrEnum):
    ACTIVE = "ACTIVE"
    PENDING_RENEWAL = "PENDING_RENEWAL"
    LAPSED = "LAPSED"


class ClaimStatus(StrEnum):
    SUBMITTED = "SUBMITTED"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    PAID = "PAID"
    DENIED = "DENIED"


class ApiModel(BaseModel):
    """camelCase on the wire, snake_case in Python; immutable."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, frozen=True)


class Policy(ApiModel):
    id: str
    type: PolicyType
    policy_number: str
    insured_item: str
    monthly_premium: Money
    coverage_amount: Money
    deductible: Money
    status: PolicyStatus
    effective_date: date
    expiration_date: date


class Claim(ApiModel):
    id: str
    policy_id: str
    claim_number: str
    filed_date: date
    description: str
    amount: Money
    status: ClaimStatus


class ClaimRequest(ApiModel):
    # All optional: missing or bad values are business failures (200, success=false), not 422s.
    policy_id: str | None = None
    description: str | None = None
    # Any JSON value: the service turns non-numbers into a friendly failure instead of a 422.
    amount: Any = None


class ClaimResult(ApiModel):
    success: bool
    message: str
    claim: Claim | None = None

    @classmethod
    def fail(cls, message: str) -> ClaimResult:
        return cls(success=False, message=message)


class GeneratedCustomer(BaseModel):
    """A newly generated customer, in insertion order."""

    model_config = ConfigDict(frozen=True)

    policies: tuple[Policy, ...]
    claims: tuple[Claim, ...]
