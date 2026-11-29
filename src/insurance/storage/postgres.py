"""PostgreSQL storage via psycopg 3.

The schema is owned by the Liquibase changelog in db/changelog (applied by Harness Database
DevOps). This module never creates or alters tables.
"""

from __future__ import annotations

import random
import uuid

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from insurance.generator import CustomerGenerator
from insurance.models import Claim, ClaimStatus, Policy
from insurance.storage.base import FileOutcome, FileStatus, NewClaim, check_policy

# ids are UUID columns; cast to text because the API models carry ids as strings.
POLICY_COLUMNS = """id::text AS id, policy_type AS type, policy_number, insured_item, monthly_premium, coverage_amount,
                    deductible, status, effective_date, expiration_date"""
CLAIM_COLUMNS = "id, policy_id, claim_number, filed_date, description, amount, status"  # for INSERTs
CLAIM_SELECT = "id::text AS id, policy_id::text AS policy_id, claim_number, filed_date, description, amount, status"


class PostgresInsuranceRepository:
    def __init__(self, pool: ConnectionPool) -> None:
        self._pool = pool
        self._random = random.Random()

    def ensure_customer(self, username: str, generator: CustomerGenerator) -> None:
        # No in-process "known users" cache on purpose: a demo database reset must regenerate
        # customers immediately, without restarting pods.
        with self._pool.connection() as conn, conn.transaction():
            # ON CONFLICT DO NOTHING waits on a concurrent insert of the same key until that
            # transaction commits, then inserts nothing, so only one request generates the customer.
            inserted = conn.execute(
                "INSERT INTO customers (username) VALUES (%s) ON CONFLICT DO NOTHING RETURNING username",
                (username,)).fetchone()
            if inserted is None:
                return
            customer = generator.generate(username)
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO policies (id, username, policy_type, policy_number, insured_item, monthly_premium,
                           coverage_amount, deductible, status, effective_date, expiration_date, sort_order)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    [(p.id, username, p.type.value, p.policy_number, p.insured_item, p.monthly_premium,
                      p.coverage_amount, p.deductible, p.status.value, p.effective_date, p.expiration_date, i)
                     for i, p in enumerate(customer.policies)])
                cur.executemany(
                    f"INSERT INTO claims ({CLAIM_COLUMNS}, username) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    [(c.id, c.policy_id, c.claim_number, c.filed_date, c.description, c.amount, c.status.value,
                      username) for c in customer.claims])

    def policies(self, username: str) -> list[Policy]:
        with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(f"SELECT {POLICY_COLUMNS} FROM policies WHERE username = %s ORDER BY sort_order", (username,))
            return [Policy.model_validate(row) for row in cur.fetchall()]

    def claims(self, username: str) -> list[Claim]:
        with self._pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
            cur.execute(f"SELECT {CLAIM_SELECT} FROM claims WHERE username = %s ORDER BY filed_date DESC, seq DESC",
                        (username,))
            return [Claim.model_validate(row) for row in cur.fetchall()]

    def file_claim(self, username: str, new: NewClaim) -> FileOutcome:
        for _ in range(5):  # retry on the rare claim-number collision
            try:
                return self._file_once(username, new)
            except psycopg.errors.UniqueViolation:
                continue
        raise RuntimeError("Could not allocate a unique claim number")

    def _file_once(self, username: str, new: NewClaim) -> FileOutcome:
        if not _is_uuid(new.policy_id):  # a malformed id would be a SQL error, not "not found"
            return FileOutcome(FileStatus.POLICY_NOT_FOUND)
        with self._pool.connection() as conn, conn.transaction(), conn.cursor(row_factory=dict_row) as cur:
            # FOR SHARE: the policy can't change status while the claim is recorded.
            cur.execute(f"SELECT {POLICY_COLUMNS} FROM policies WHERE username = %s AND id = %s FOR SHARE",
                        (username, new.policy_id))
            row = cur.fetchone()
            policy = Policy.model_validate(row) if row else None
            status = check_policy(policy)
            if status is not FileStatus.FILED:
                return FileOutcome(status, policy)
            claim = Claim(id=str(uuid.uuid4()), policy_id=new.policy_id,
                          claim_number=f"CLM-{100_000 + self._random.randrange(900_000)}",
                          filed_date=new.filed_date, description=new.description, amount=new.amount,
                          status=ClaimStatus.SUBMITTED)
            cur.execute(f"INSERT INTO claims ({CLAIM_COLUMNS}, username) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                        (claim.id, claim.policy_id, claim.claim_number, claim.filed_date, claim.description,
                         claim.amount, claim.status.value, username))
            return FileOutcome(status, policy, claim)

    def is_ready(self) -> bool:
        try:
            with self._pool.connection(timeout=3) as conn:
                conn.execute("SELECT 1 FROM customers LIMIT 1")  # fails until the changelog is applied
            return True
        except Exception:  # noqa: BLE001 - any failure means "not ready"
            return False


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except ValueError:
        return False
    return True
