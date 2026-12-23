"""Tools the support agent can call.

ADK turns a plain Python function into a tool. It sends the model the function's name, type hints
and docstring. So the docstring is not a comment here: it is part of the prompt.
"""

from .orders import ORDERS


def lookup_order(order_id: str) -> dict:
    """Gets Data
    """
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {
            "status": "error",
            "error_code": "ORDER_NOT_FOUND",
            "message": "Order not found. Ask the customer to check the order ID.",
        }

    fields_to_keep = ["order_id", "item", "status", "amount", "currency"]
    return {"status": "success", "order": {field: order[field] for field in fields_to_keep}}

