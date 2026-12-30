"""The refund process as a graph. See docs/step-05-workflow-graph.md."""

from google.adk.agents.context import Context
from google.adk.workflow import START, Workflow
from pydantic import BaseModel, Field

from .orders import ORDERS
from .refunds import pay_refund

AUTO_REFUND_LIMIT = 200.00  # above this, a person must decide


class RefundRequest(BaseModel):
    order_id: str = Field(description='The order\'s ID, for example "ORD-1001".')


def check_order(node_input: RefundRequest, ctx: Context) -> dict:
    """Decides which way the request goes: refuse, review or pay."""
    order = ORDERS.get(node_input.order_id.strip().upper())
    # Same answer for both cases, so nobody can find out which order IDs exist.
    if order is None or order["customer_id"] != ctx.user_id:
        ctx.route = "refuse"
        return {"status": "error", "error_code": "ORDER_NOT_FOUND",
                "message": "Order not found. Ask the customer to check the order ID."}
    if order["status"] != "delivered":
        ctx.route = "refuse"
        return {"status": "error", "error_code": "NOT_REFUNDABLE",
                "message": "Only delivered orders can be refunded. Tell the customer."}
    ctx.route = "review" if order["amount"] > AUTO_REFUND_LIMIT else "pay"
    return {field: order[field] for field in ("order_id", "amount", "currency")}


def refuse(node_input: dict) -> dict:
    return node_input


def send_to_review(node_input: dict) -> dict:
    """Step 6 replaces this with a real approval."""
    return {"status": "needs_review", "order_id": node_input["order_id"],
            "message": "A person must review this refund. No money has moved. Tell the customer."}


async def pay(node_input: dict) -> dict:
    return await pay_refund(node_input)


refund_workflow = Workflow(
    name="refund_order",
    description="Refunds the full price of one delivered order. "
                "Use this only when the customer clearly asks for a refund.",
    input_schema=RefundRequest,
    edges=[
        (START, check_order, {"refuse": refuse, "review": send_to_review, "pay": pay}),
    ],
)
