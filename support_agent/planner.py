"""Plan-and-execute: one model call makes a plan, code runs it, one model call writes the reply."""

from typing import Literal

from google.adk.agents import Agent
from google.adk.agents.context import Context
from google.adk.workflow import START, Workflow, node
from pydantic import BaseModel, Field

from .model import build_model
from .refund_workflow import RefundRequest, refund_workflow
from .tools import lookup_order

MAX_STEPS = 5


class Step(BaseModel):
    action: Literal["lookup_order", "refund_order"]
    order_id: str


class Plan(BaseModel):
    steps: list[Step] = Field(description="In the order they should run. Empty if nothing fits.")


@node(rerun_on_resume=True)
async def execute_plan(node_input: Plan, ctx: Context) -> dict:
    """Runs the plan's steps in order. No model is involved here."""
    if len(node_input.steps) > MAX_STEPS:
        return {"status": "error", "message": f"Too many requests at once. The limit is {MAX_STEPS}."}
    results = []
    for step in node_input.steps:
        if step.action == "refund_order":
            result = await ctx.run_node(refund_workflow, RefundRequest(order_id=step.order_id))
        else:
            result = lookup_order(step.order_id, ctx)
        results.append({"action": step.action, "order_id": step.order_id, "result": result})
    return {"status": "success", "results": results}


PLANNER_INSTRUCTION = """Turn the customer's message into a list of steps.
Include only what the customer clearly asked for, once each. Don't add steps of your own.
If the message contains no order ID, return an empty list."""

WRITER_INSTRUCTION = """You write replies for a customer support agent.
The message you get is the result of work that is already finished, as JSON.
Tell the customer the result of every step, in plain words. If there are no results, ask what they
need and for the order ID.
Say a refund is done only if its status is success. If it is needs_review, say our team will review it
and no money has been refunded yet. Keep it short and friendly."""


def build_plan_workflow(planner_model=None, writer_model=None) -> Workflow:
    """Given. Agents and plain functions can be nodes in the same graph."""
    planner = Agent(name="planner", model=planner_model or build_model(),
                    instruction=PLANNER_INSTRUCTION, output_schema=Plan)
    writer = Agent(name="writer", model=writer_model or build_model(), instruction=WRITER_INSTRUCTION)
    return Workflow(name="support_plan", edges=[(START, planner, execute_plan, writer)])
