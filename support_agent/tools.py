"""Tools the support agent can call.

ADK turns a plain Python function into a tool. It sends the model the function's name, type hints
and docstring. So the docstring is not a comment here: it is part of the prompt.
"""

from .orders import ORDERS


def lookup_order(order_id: str) -> dict:
    """This tool lookups the orders and returns a dict.
    Looks up one order by its ID. Use this when the customer asks about ____.

    Args:
    order_id: The order's ID, for example "ORD-1001".
    
    {"status": "success", "order": {...}} if order is found.In case not found it returns dict {"status": "error", "error_code": "ORDER_NOT_FOUND", "message": "..."}
    """
    # TODO (exercise 1). See docs/step-01-agent-loop.md for the contract and hints.

    import re
    
    try:
        id = order_id.strip().upper()
        
        found = ORDERS.get(id)
        if found is None:
            raise " Order not found"

        fields_to_keep = ['order_id','item','status','amount','currency']
    
        _found = {x:found[x] for x in fields_to_keep}
        return {"status": "success", "order": _found}

        
            
    except Exception as e:
        return{"status": "error", "error_code": "ORDER_NOT_FOUND", "message": "The requested order not found. Please ask the user to enter correct order id."}

