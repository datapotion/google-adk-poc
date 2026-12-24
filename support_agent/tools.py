"""Tools the support agent can call.

ADK turns a plain Python function into a tool. It sends the model the function's name, type hints
and docstring. So the docstring is not a comment here: it is part of the prompt.
"""

from google.adk.tools import ToolContext

from .orders import ORDERS


def lookup_order(order_id: str, tool_context: ToolContext) -> dict:
    """Looks up one order by its ID.

    Use this when the customer asks about an order's status, item or price.

    Args:
        order_id: The order's ID, for example "ORD-1001".
    """
    order = ORDERS.get(order_id.strip().upper())
    # Same answer for both cases, so nobody can find out which order IDs exist.
    if order is None or order["customer_id"] != tool_context.user_id:
        return {
            "status": "error",
            "error_code": "ORDER_NOT_FOUND",
            "message": "Order not found. Ask the customer to check the order ID.",
        }

    fields_to_keep = ["order_id", "item", "status", "amount", "currency"]
    return {"status": "success", "order": {field: order[field] for field in fields_to_keep}}

