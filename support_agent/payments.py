"""A fake payment provider that can fail on purpose. Given: read it, but you don't need to change it.

Like real providers, it accepts an idempotency key: the same key never moves money twice.
"""

import sqlite3
import uuid
from contextlib import closing


class TemporaryPaymentError(Exception):
    """Trying again may work: a timeout, or the provider is down."""


class PermanentPaymentError(Exception):
    """Trying again won't help: for example, the card account is closed."""


class FakePayments:
    """`failures` are used up one per call.

    unavailable  fails before any money moves
    timeout      the money moves, but the reply is lost
    declined     fails permanently
    """

    def __init__(self, path: str, failures: list[str] | None = None):
        self._path = path
        self._failures = list(failures or [])
        self.calls = 0
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS provider_refunds "
                       "(idempotency_key TEXT PRIMARY KEY, refund_id TEXT, amount_cents INTEGER)")

    async def refund(self, amount_cents: int, idempotency_key: str) -> str:
        """Refund the customer and return the refund ID."""
        self.calls += 1
        failure = self._failures.pop(0) if self._failures else None
        if failure == "unavailable":
            raise TemporaryPaymentError("provider unavailable")
        if failure == "declined":
            raise PermanentPaymentError("refund declined")
        with closing(sqlite3.connect(self._path)) as db, db:
            db.execute("INSERT OR IGNORE INTO provider_refunds VALUES (?, ?, ?)",
                       (idempotency_key, f"RF-{uuid.uuid4().hex[:8]}", amount_cents))
            refund_id = db.execute("SELECT refund_id FROM provider_refunds WHERE idempotency_key = ?",
                                   (idempotency_key,)).fetchone()[0]
        if failure == "timeout":
            raise TemporaryPaymentError("timed out waiting for the reply")
        return refund_id

    def total_refunded_cents(self) -> int:
        with closing(sqlite3.connect(self._path)) as db:
            return db.execute("SELECT COALESCE(SUM(amount_cents), 0) FROM provider_refunds").fetchone()[0]
