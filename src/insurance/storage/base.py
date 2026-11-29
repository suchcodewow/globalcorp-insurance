from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from insurance.generator import CustomerGenerator
from insurance.models import Claim, Policy, PolicyStatus


class FileStatus(Enum):
    FILED = "filed"
    POLICY_NOT_FOUND = "policy_not_found"
    POLICY_LAPSED = "policy_lapsed"


@dataclass(frozen=True)
class FileOutcome:
    status: FileStatus
    policy: Policy | None = None
    claim: Claim | None = None


@dataclass(frozen=True)
class NewClaim:
    """A validated claim to record. The store assigns the id and claim number."""

    policy_id: str
    description: str
    amount: object  # Decimal
    filed_date: object  # date


class InsuranceRepository(Protocol):
    def ensure_customer(self, username: str, generator: CustomerGenerator) -> None:
        """Get or create: generate and store the customer the first time a username is seen.
        Must be safe when two first requests for the same user arrive at once."""

    def policies(self, username: str) -> list[Policy]: ...

    def claims(self, username: str) -> list[Claim]:
        """Newest first: latest filed date, then most recently recorded."""

    def file_claim(self, username: str, claim: NewClaim) -> FileOutcome: ...

    def is_ready(self) -> bool: ...


def check_policy(policy: Policy | None) -> FileStatus:
    if policy is None:
        return FileStatus.POLICY_NOT_FOUND
    if policy.status is PolicyStatus.LAPSED:
        return FileStatus.POLICY_LAPSED
    return FileStatus.FILED
