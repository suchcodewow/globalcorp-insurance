from __future__ import annotations

import random
import threading
import uuid

from insurance.generator import CustomerGenerator, unique_claim_number
from insurance.models import Claim, ClaimStatus, Policy
from insurance.storage.base import FileOutcome, FileStatus, NewClaim, check_policy


class _Book:
    def __init__(self, policies: tuple[Policy, ...], claims: tuple[Claim, ...]) -> None:
        self.lock = threading.Lock()
        self.policies = list(policies)
        self.claims = list(claims)


class InMemoryInsuranceRepository:
    """Process-local storage. Lost on restart, but regenerated identically from the username."""

    def __init__(self) -> None:
        self._books: dict[str, _Book] = {}
        self._create_lock = threading.Lock()
        self._random = random.Random()

    def ensure_customer(self, username: str, generator: CustomerGenerator) -> None:
        if username in self._books:
            return
        with self._create_lock:  # one generation per user, even under concurrent first requests
            if username not in self._books:
                customer = generator.generate(username)
                self._books[username] = _Book(customer.policies, customer.claims)

    def policies(self, username: str) -> list[Policy]:
        book = self._book(username)
        with book.lock:
            return list(book.policies)

    def claims(self, username: str) -> list[Claim]:
        book = self._book(username)
        with book.lock:
            # Reverse insertion order, then a stable sort by date: same date => newest entry first.
            return sorted(reversed(book.claims), key=lambda c: c.filed_date, reverse=True)

    def file_claim(self, username: str, new: NewClaim) -> FileOutcome:
        book = self._book(username)
        with book.lock:
            policy = next((p for p in book.policies if p.id == new.policy_id), None)
            status = check_policy(policy)
            if status is not FileStatus.FILED:
                return FileOutcome(status, policy)
            number = unique_claim_number(self._random, {c.claim_number for c in book.claims})
            claim = Claim(id=str(uuid.uuid4()), policy_id=new.policy_id, claim_number=number,
                          filed_date=new.filed_date, description=new.description, amount=new.amount,
                          status=ClaimStatus.SUBMITTED)
            book.claims.append(claim)
            return FileOutcome(status, policy, claim)

    def is_ready(self) -> bool:
        return True

    def _book(self, username: str) -> _Book:
        try:
            return self._books[username]
        except KeyError:
            raise LookupError(f"Customer {username!r} has not been ensured") from None
