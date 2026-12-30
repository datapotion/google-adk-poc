"""Refund logic. See docs/step-02-refund-tools.md.

Since step 5 the agent uses refund_workflow.py, which calls pay_refund.
"""

import asyncio
import random

from google.adk.tools import ToolContext

from .orders import ORDERS
from .payments import FakePayments, PermanentPaymentError, TemporaryPaymentError
from .services import get_payments, get_store

MAX_ATTEMPTS = 3
BASE_DELAY_SECONDS = 0.5


async def refund_with_retry(payments: FakePayments, amount_cents: int, idempotency_key: str) -> str:
    """Call payments.refund(...), retrying temporary errors only. Returns the refund ID."""
    for attempt in range(MAX_ATTEMPTS):
        try:
            return await payments.refund(amount_cents=amount_cents, idempotency_key=idempotency_key)
        except TemporaryPaymentError:
            if attempt == MAX_ATTEMPTS - 1:
                raise
            await asyncio.sleep(BASE_DELAY_SECONDS * 2 ** attempt * random.uniform(0.5, 1.5))


def _error(error_code: str, message: str) -> dict:
    return {"status": "error", "error_code": error_code, "message": message}


async def pay_refund(order: dict) -> dict:
    """Refund an order that has already been checked. Safe to call twice: it pays only once."""
    order_id = order["order_id"]
    amount_cents = round(order["amount"] * 100)
    refund_row = get_store().start(order_id, amount_cents)
    already_refunded = refund_row["status"] == "succeeded"

    if already_refunded:
        refund_id = refund_row["refund_id"]
    else:
        try:
            refund_id = await refund_with_retry(
                get_payments(), amount_cents, idempotency_key=f"refund-{order_id}")
        except TemporaryPaymentError:
            return _error("PAYMENT_UNAVAILABLE",
                          "The refund is not confirmed. Ask the customer to try again later.")
        except PermanentPaymentError:
            return _error("REFUND_DECLINED",
                          "The refund was declined. Don't try again. Tell the customer it was declined.")
        get_store().mark_succeeded(order_id, refund_id)

    return {
        "status": "success",
        "refund_id": refund_id,
        "amount": order["amount"],
        "currency": order["currency"],
        "already_refunded": already_refunded,
    }


async def refund_order(order_id: str, tool_context: ToolContext) -> dict:
    """Refunds the full price of one delivered order.

    Use this only when the customer clearly asks for a refund.

    Args:
        order_id: The order's ID, for example "ORD-1001".
    """
    order_id = order_id.strip().upper()
    user_id = tool_context.user_id
    found = ORDERS.get(order_id)

    # Same answer for both cases, so nobody can find out which order IDs exist.
    if found is None or found["customer_id"] != user_id:
        return _error("ORDER_NOT_FOUND", "Order not found. Ask the customer to check the order ID.")

    if found["status"] != "delivered":
        return _error("NOT_REFUNDABLE", "Only delivered orders can be refunded. Tell the customer.")

    return await pay_refund(found)
