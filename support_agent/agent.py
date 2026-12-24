"""The support agent. `root_agent` is the name ADK looks for."""

from google.adk.agents import Agent

from .model import build_model
from .refunds import refund_order
from .tools import lookup_order

INSTRUCTION = """You are a customer support agent for an online store.
Use the lookup_order tool for any question about a specific order. Never guess order details.
If the customer hasn't given an order ID, ask for it.
If the order isn't found, say so and ask them to check the ID.
Use the refund_order tool only when the customer clearly asks for a refund. Only delivered orders can be refunded.
Say a refund is done only if refund_order returned success. If it returned an error, explain it simply.
You can't cancel or change orders, so never say that you did.
Keep answers short and friendly."""

root_agent = Agent(
    name="support_agent",
    model=build_model(),
    description="Answers customer questions about their orders and refunds delivered ones.",
    instruction=INSTRUCTION,
    tools=[lookup_order, refund_order],
)
