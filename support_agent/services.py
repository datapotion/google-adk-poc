"""Creates the stores and the payment provider once, on first use. Tests replace them."""

import os
from functools import lru_cache

from .approval_store import ApprovalStore
from .payments import FakePayments
from .refund_store import RefundStore


def _db_path() -> str:
    return os.getenv("SUPPORT_DB", "support.db")


@lru_cache
def get_store() -> RefundStore:
    return RefundStore(_db_path())


@lru_cache
def get_approvals() -> ApprovalStore:
    return ApprovalStore(_db_path())


@lru_cache
def get_payments() -> FakePayments:
    # For example PAYMENT_FAILURES=timeout,unavailable
    failures = [f.strip() for f in os.getenv("PAYMENT_FAILURES", "").split(",") if f.strip()]
    return FakePayments(_db_path(), failures)
