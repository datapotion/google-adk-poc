"""Our own record of refunds, in SQLite. Given: read it, but you don't need to change it."""

import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS refunds (
    order_id     TEXT PRIMARY KEY,   -- the database itself allows only one refund per order
    amount_cents INTEGER NOT NULL,   -- whole cents: floats can't store most prices exactly
    status       TEXT NOT NULL CHECK (status IN ('pending', 'succeeded')),
    refund_id    TEXT
)
"""


class RefundStore:
    def __init__(self, path: str):
        self._path = path
        with closing(self._connect()) as db, db:
            db.execute(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path)
        db.row_factory = sqlite3.Row
        return db

    def start(self, order_id: str, amount_cents: int) -> dict:
        """Record a pending refund, or do nothing if the order has one. Returns the saved record."""
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO refunds (order_id, amount_cents, status) VALUES (?, ?, 'pending')",
                (order_id, amount_cents))
            row = db.execute("SELECT * FROM refunds WHERE order_id = ?", (order_id,)).fetchone()
            return dict(row)

    def get(self, order_id: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM refunds WHERE order_id = ?", (order_id,)).fetchone()
            return dict(row) if row else None

    def mark_succeeded(self, order_id: str, refund_id: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("UPDATE refunds SET status = 'succeeded', refund_id = ? WHERE order_id = ?",
                       (refund_id, order_id))
