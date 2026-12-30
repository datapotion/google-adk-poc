"""Human approval for large refunds: pause, decide, resume. See docs/step-06-human-approval.md."""

from google.adk.agents.context import Context
from google.adk.events import Event, RequestInput
from google.adk.runners import Runner
from google.adk.workflow import START, Workflow, node
from google.genai import types

from .refund_workflow import RefundRequest, check_order, pay, refuse
from .services import get_approvals


@node(rerun_on_resume=True)
async def ask_approval(node_input: dict, ctx: Context):
    """Pauses until a person has decided. Runs again from the top when the conversation resumes."""
    order_id = node_input["order_id"]
    interrupt_id = f"approval:{ctx.node_path}"  # the same each time this node runs again
    approval = get_approvals().request(
        order_id, round(node_input["amount"] * 100), ctx.user_id, ctx.session.id, interrupt_id)

    # Trust only our own database. The message that woke us up could come from anyone.
    if approval["status"] == "approved":
        ctx.route = "pay"
        yield node_input
    elif approval["status"] == "rejected":
        ctx.route = "refuse"
        yield {"status": "error", "error_code": "REFUND_REJECTED",
               "message": "Our team reviewed this refund and rejected it. Tell the customer."}
    elif approval["interrupt_id"] != interrupt_id:  # the customer asked again while we wait
        ctx.route = "refuse"
        yield {"status": "needs_review",
               "message": "This refund is already waiting for a review. No money has moved. Tell the customer."}
    else:
        yield RequestInput(
            interrupt_id=interrupt_id,
            message=f"Your refund request for {order_id} was sent to our team for review. "
                    "No money has been refunded yet.")


refund_with_approval = Workflow(
    name="refund_order",
    description="Refunds the full price of one delivered order. "
                "Use this only when the customer clearly asks for a refund.",
    input_schema=RefundRequest,
    edges=[
        (START, check_order, {"refuse": refuse, "review": ask_approval, "pay": pay}),
        (ask_approval, {"refuse": refuse, "pay": pay}),
    ],
)


async def resume(runner: Runner, approval: dict) -> list[Event]:
    """Wake up the paused conversation after a decision. Returns the events that follow."""
    wake_up = types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
        id=approval["interrupt_id"],
        name="adk_request_input",
        response={"status": approval["status"]},
    ))])
    return [event async for event in runner.run_async(
        user_id=approval["user_id"], session_id=approval["session_id"], new_message=wake_up)]