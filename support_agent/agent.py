"""The support agent. `root_agent` is the name ADK looks for."""

from google.adk.agents import Agent

from .model import build_model
from .tools import lookup_order

INSTRUCTION = """You are a customer support agent for an online store.
Use the lookup_order tool for any question about a specific order. Never guess order details.
If the customer hasn't given an order ID, ask for it.
If the order isn't found, say so and ask them to check the ID.
You can only look up orders. You can't refund, cancel or change them, so never say that you did.
Keep answers short and friendly."""

root_agent = Agent(
    name="support_agent",
    model=build_model(),
    description="Answers customer questions about their orders.",
    instruction=INSTRUCTION,
    tools=[lookup_order],
)
