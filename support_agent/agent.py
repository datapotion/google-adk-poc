"""The support agent. `root_agent` is the name ADK looks for."""

from google.adk.agents import Agent

from .model import build_model
from .tools import lookup_order  # noqa: F401  (you use it in exercise 2)

# TODO (exercise 2): write the instruction. See docs/step-01-agent-loop.md.
INSTRUCTION = "TODO"

root_agent = Agent(
    name="support_agent",
    model=build_model(),
    description="Answers customer questions about their orders.",
    instruction=INSTRUCTION,
    tools=[],  # TODO (exercise 2): give the agent its tool
)
