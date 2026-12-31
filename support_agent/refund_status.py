"""A read-only tool, so a question about a refund never has to call the tool that moves money. Given."""

from google.adk.tools import ToolContext

from .orders import ORDERS
from .services import get_approvals, get_store


def refund_status(order_id: str, tool_context: ToolContext) -> dict:
    """Shows how far a refund is. It never starts one.

    Use this when the customer asks about a refund they already asked for.

    Args:
        order_id: The order's ID, for example "ORD-1001".
    """
    order_id = order_id.strip().upper()
    order = ORDERS.get(order_id)
    # Same answer for both cases, so nobody can find out which order IDs exist.
    if order is None or order["customer_id"] != tool_context.user_id:
        return {"status": "error", "error_code": "ORDER_NOT_FOUND",
                "message": "Order not found. Ask the customer to check the order ID."}

    refund = get_store().get(order_id)
    approval = get_approvals().get(order_id)
    if refund and refund["status"] == "succeeded":
        return {"status": "success", "refund": "paid", "refund_id": refund["refund_id"]}
    if approval and approval["status"] == "pending":
        return {"status": "success", "refund": "waiting_for_review"}
    if approval and approval["status"] == "rejected":
        return {"status": "success", "refund": "rejected"}
    if refund or approval:  # it was started or approved, but we have no proof of payment
        return {"status": "success", "refund": "not_confirmed"}
    return {"status": "success", "refund": "not_requested"}
