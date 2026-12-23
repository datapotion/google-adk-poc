"""Tools the support agent can call.

ADK turns a plain Python function into a tool. It sends the model the function's name, type hints
and docstring. So the docstring is not a comment here: it is part of the prompt.
"""

from .orders import ORDERS


def lookup_order(order_id: str) -> dict:
    """Looks up one order by its ID.

    Use this when the customer asks about an order's status, item or price.

    Args:
        order_id: The order's ID, for example "ORD-1001".
    """
    order = ORDERS.get(order_id.strip().upper())
    if order is None:

        raise KeyError("Order not found")
        # return {
        #     "status": "error",
        #     "error_code": "ORDER_NOT_FOUND",
        #     "message": "Order not found. Ask the customer to check the order ID.",
        # }

    fields_to_keep = ["order_id", "item", "status", "amount", "currency"]
    return {"status": "success", "order": {field: order[field] for field in fields_to_keep}}

