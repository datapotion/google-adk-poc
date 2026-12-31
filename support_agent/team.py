"""Three ways to split the work between agents. See docs/step-07-multi-agent.md."""

from typing import Literal

from google.adk.agents import Agent
from google.adk.agents.context import Context
from google.adk.workflow import START, Workflow
from google.genai import types
from pydantic import BaseModel

from .approvals import refund_with_approval
from .model import build_model
from .refund_status import refund_status
from .tools import lookup_order

ORDERS_INSTRUCTION = """You answer questions about orders for an online store.
Use the lookup_order tool. Never guess order details. If there is no order ID, ask for it.
You can't change, cancel or refund orders, so never say that you did. Keep answers short and friendly."""

REFUNDS_INSTRUCTION = """You handle refunds for an online store. If there is no order ID, ask for it.
Use refund_order only when the customer clearly asks for a refund.
Use refund_status when they ask about a refund they already asked for.
Say a refund is done only if a tool says so. If it needs a review, say that our team will review it and
that no money has been refunded yet. If there is an error, explain it simply. Keep answers short and friendly."""

FRONT_DESK_INSTRUCTION = """You are the front desk of an online store's customer support.
Send the customer to the agent that fits the request. Don't answer order or refund questions yourself.
If no agent fits, say what we can help with: orders and refunds."""

SUPERVISOR_INSTRUCTION = """You run customer support for an online store. You talk to the customer.
Give each part of the request to the agent that fits. That agent sees only the text you send, not the
conversation, so include the order ID and everything else it needs.
Then write one short, friendly reply from the results. Never add facts that no agent gave you.
If no agent fits, say what we can help with: orders and refunds."""

CLASSIFIER_INSTRUCTION = """Choose the topic of the customer's message.
orders: status, item or price of an order. refunds: asking for a refund, or about one.
other: anything else."""


def build_specialists(model, mode: str) -> list[Agent]:
    """Given. New agents on every call, because an agent can have only one parent."""
    orders_agent = Agent(
        name="orders_agent", mode=mode, model=model, instruction=ORDERS_INSTRUCTION,
        description="Answers questions about an order's status, item or price.",
        tools=[lookup_order])
    refunds_agent = Agent(
        name="refunds_agent", mode=mode, model=model, instruction=REFUNDS_INSTRUCTION,
        description="Makes refunds, and answers questions about refunds.",
        tools=[refund_with_approval, refund_status])
    if mode == "single_turn":  # these do one job and return, so they must not pass the customer on
        for agent in (orders_agent, refunds_agent):
            agent.disallow_transfer_to_parent = agent.disallow_transfer_to_peers = True
    return [orders_agent, refunds_agent]


# ---- Exercise 1: handoff and supervisor --------------------------------------------------------
def build_handoff_team(model=None) -> Agent:
    """The front desk passes the whole conversation to a specialist, who then talks to the customer."""
    model = model or build_model()
    return Agent(
        name="front_desk", model=model, instruction=FRONT_DESK_INSTRUCTION,
        sub_agents=build_specialists(model, "chat"))


def build_supervisor_team(model=None) -> Agent:
    """The supervisor calls specialists like tools and writes every reply itself."""
    model = model or build_model()
    return Agent(
        name="supervisor", model=model, instruction=SUPERVISOR_INSTRUCTION,
        sub_agents=build_specialists(model, "single_turn"))


# ---- Exercise 2: router ------------------------------------------------------------------------
class Topic(BaseModel):
    topic: Literal["orders", "refunds", "other"]


def pick_specialist(node_input: Topic, ctx: Context) -> str:
    """Sets the route. Returns the customer's message, which becomes the specialist's input."""
    ctx.route = node_input.topic
    return "".join(part.text or "" for part in ctx.user_content.parts)


def say_what_we_do(node_input: str) -> types.Content:
    """Given. A fixed answer needs no model."""
    return types.Content(role="model", parts=[types.Part(text="I can help with orders and refunds.")])


def build_router(model=None) -> Workflow:
    """One model call picks the topic, then code sends the message to one specialist."""
    model = model or build_model()
    classifier = Agent(
        name="classifier", model=model, instruction=CLASSIFIER_INSTRUCTION, output_schema=Topic)
    orders_agent, refunds_agent = build_specialists(model, "single_turn")
    return Workflow(name="support_router", edges=[
        (START, classifier, pick_specialist,
         {"orders": orders_agent, "refunds": refunds_agent, "other": say_what_we_do}),
    ])
