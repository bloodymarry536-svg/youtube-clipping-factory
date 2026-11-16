"""Customer resource-credit ledger for the hybrid package model.

Credits are internal accounting units, not provider tokens or money.
This module does not collect payments or call paid services.
"""
from typing import Any

from .db import connect, init_db, utc_now


class InsufficientCredits(ValueError):
    """Raised when a debit would make a customer's balance negative."""


class IdempotencyConflict(ValueError):
    """Raised when an idempotency key is reused for a different ledger entry."""


def get_credit_balance(customer_ref: str) -> int:
    if not customer_ref.strip():
        raise ValueError("customer_ref is required")
    init_db()
    with connect() as db:
        row = db.execute(
            """SELECT COALESCE(SUM(CASE WHEN entry_type='grant' THEN amount
                       ELSE -amount END), 0) AS balance
               FROM resource_ledger WHERE customer_ref=?""",
            (customer_ref.strip(),),
        ).fetchone()
    return int(row["balance"])


def record_resource_entry(
    customer_ref: str,
    entry_type: str,
    amount: int,
    reason: str,
    idempotency_key: str,
    reference: str = "",
) -> tuple[dict[str, Any], bool]:
    """Append a grant/debit once; return (entry, created).

    The caller must verify any payment before granting credits. No payment
    gateway or automatic top-up is implemented here.
    """
    customer_ref = customer_ref.strip()
    reason = reason.strip()
    idempotency_key = idempotency_key.strip()
    if not customer_ref or not reason or not idempotency_key:
        raise ValueError("customer_ref, reason and idempotency_key are required")
    if entry_type not in {"grant", "debit"}:
        raise ValueError("entry_type must be 'grant' or 'debit'")
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise ValueError("amount must be a positive integer")

    init_db()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        existing = db.execute(
            "SELECT * FROM resource_ledger WHERE idempotency_key=?",
            (idempotency_key,),
        ).fetchone()
        if existing:
            item = dict(existing)
            expected = (customer_ref, entry_type, amount, reason, reference)
            actual = (item["customer_ref"], item["entry_type"], item["amount"],
                      item["reason"], item["reference"])
            if actual != expected:
                raise IdempotencyConflict("This idempotency key already belongs to a different entry.")
            return item, False

        if entry_type == "debit":
            row = db.execute(
                """SELECT COALESCE(SUM(CASE WHEN entry_type='grant' THEN amount
                           ELSE -amount END), 0) AS balance
                   FROM resource_ledger WHERE customer_ref=?""",
                (customer_ref,),
            ).fetchone()
            if int(row["balance"]) < amount:
                raise InsufficientCredits("Not enough resource credits; the job must pause.")
        cur = db.execute(
            """INSERT INTO resource_ledger(
                   customer_ref,entry_type,amount,reason,reference,idempotency_key,created_at
               ) VALUES(?,?,?,?,?,?,?)""",
            (customer_ref, entry_type, amount, reason, reference, idempotency_key, utc_now()),
        )
        row = db.execute("SELECT * FROM resource_ledger WHERE id=?", (cur.lastrowid,)).fetchone()
        return dict(row), True


def list_resource_entries(customer_ref: str, limit: int = 100) -> list[dict[str, Any]]:
    if not customer_ref.strip():
        raise ValueError("customer_ref is required")
    if limit < 1 or limit > 500:
        raise ValueError("limit must be between 1 and 500")
    init_db()
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM resource_ledger WHERE customer_ref=? ORDER BY id DESC LIMIT ?",
            (customer_ref.strip(), limit),
        ).fetchall()
    return [dict(row) for row in rows]
