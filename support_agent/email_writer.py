"""Reflection: one agent writes, another one checks, code decides when to stop. See docs/step-07-multi-agent.md."""

import json

from google.adk.agents import Agent
from google.adk.agents.context import Context
from google.adk.workflow import START, Workflow, node
from pydantic import BaseModel

from .model import build_model
from .refund_status import refund_status
from .tools import lookup_order

MAX_ROUNDS = 3

WRITER_INSTRUCTION = """Write a short, friendly email that tells the customer about their order and refund.
Use only the facts you get. If you get a problem with your last draft, fix it.
Reply with the email text only."""

CRITIC_INSTRUCTION = """You check an email before it is sent to a customer. You get the facts and the email.
Fail it if it says anything that is not in the facts, or promises a date, a time, a follow-up or a payment
that is not in the facts. Don't fail it for style.
Name the problem first, or write "none". Then decide."""


class Review(BaseModel):
    problem: str  # first, so the model explains before it decides
    passed: bool


def gather_facts(node_input: str, ctx: Context) -> dict:
    """Given. The facts come from our own data, not from a model."""
    return {"order": lookup_order(node_input, ctx), "refund": refund_status(node_input, ctx)}


# ---- Exercise 3 --------------------------------------------------------------------------------
async def write_until_good(ctx: Context, writer: Agent, critic: Agent, facts: dict) -> dict:
    """Write, check, and write again. Stops after MAX_ROUNDS and leaves it to a person."""
    facts_text = json.dumps(facts)
    draft, problem = "none", "none"
    for round_number in range(1, MAX_ROUNDS + 1):
        draft = await ctx.run_node(
            writer, f"FACTS: {facts_text}\nLAST DRAFT: {draft}\nPROBLEM: {problem}")
        review = Review.model_validate(
            await ctx.run_node(critic, f"FACTS: {facts_text}\nEMAIL: {draft}"))
        if review.passed:
            return {"status": "ready", "rounds": round_number, "email": draft}
        problem = review.problem
    return {"status": "needs_person", "rounds": MAX_ROUNDS, "problem": problem}


def build_email_workflow(writer_model=None, critic_model=None) -> Workflow:
    """Given. The input message is an order ID."""
    writer = Agent(name="writer", model=writer_model or build_model(), instruction=WRITER_INSTRUCTION)
    critic = Agent(name="critic", model=critic_model or build_model(),
                   instruction=CRITIC_INSTRUCTION, output_schema=Review)

    @node(rerun_on_resume=True)
    async def write_email(node_input: dict, ctx: Context) -> dict:
        return await write_until_good(ctx, writer, critic, node_input)

    return Workflow(name="email_writer", edges=[(START, gather_facts, write_email)])
