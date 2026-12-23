"""Tools the support agent can call.

ADK turns a plain Python function into a tool. It sends the model the function's name, type hints
and docstring. So the docstring is not a comment here: it is part of the prompt.
"""

from .orders import ORDERS


def lookup_order(order_id: str) -> dict:
    """This tool lookups the orders and returns a dict 
    {"status": "success", "order": {...}} if order is found.In case not found it returns dict {"status": "error", "error_code": "ORDER_NOT_FOUND", "message": "..."}
    """
    # TODO (exercise 1). See docs/step-01-agent-loop.md for the contract and hints.

    found = ORDERS.get(order_id.strip(),None)
    fields_to_keep = ['order_id','item','status','amount','currency']
    
    if found:
        _found = {found[x] for x in fields_to_keep}
        return {"status": "success", "order": _found}
    else:
        return
        {"status": "error", "ORDER_400": "ORDER_NOT_FOUND", "message": "The requested order not found. Please ask the user to enter correct order id"}
