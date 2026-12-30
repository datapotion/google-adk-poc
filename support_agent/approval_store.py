"""Approval requests, in SQLite. Given: read it, but you don't need to change it."""

import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals (
    order_id     TEXT PRIMARY KEY,   -- one approval request per order
    amount_cents INTEGER NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
    decided_by   TEXT,
    user_id      TEXT NOT NULL,      -- these three say which paused conversation to wake up
    session_id   TEXT NOT NULL,
    interrupt_id TEXT NOT NULL
)
"""


class ApprovalStore:
    def __init__(self, path: str):
        self._path = path
        with closing(self._connect()) as db, db:
            db.execute(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self._path)
        db.row_factory = sqlite3.Row
        return db

    def request(self, order_id: str, amount_cents: int, user_id: str, session_id: str,
                interrupt_id: str) -> dict:
        """Save a pending request, or do nothing if the order has one. Returns the saved record."""
        with closing(self._connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO approvals VALUES (?, ?, 'pending', NULL, ?, ?, ?)",
                       (order_id, amount_cents, user_id, session_id, interrupt_id))
        return self.get(order_id)

    def get(self, order_id: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM approvals WHERE order_id = ?", (order_id,)).fetchone()
            return dict(row) if row else None

    def pending(self) -> list[dict]:
        with closing(self._connect()) as db:
            return [dict(row) for row in db.execute("SELECT * FROM approvals WHERE status = 'pending'")]

    def decide(self, order_id: str, approved: bool, decided_by: str) -> bool:
        """Save the decision. Returns False if there is no pending request: the first decision wins."""
        with closing(self._connect()) as db, db:
            changed = db.execute(
                "UPDATE approvals SET status = ?, decided_by = ? WHERE order_id = ? AND status = 'pending'",
                ("approved" if approved else "rejected", decided_by, order_id))
            return changed.rowcount == 1
