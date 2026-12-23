"""Runs one user turn through ADK's Runner."""

from google.adk.events import Event
from google.adk.runners import Runner
from google.genai import types


async def run_turn(runner: Runner, user_id: str, session_id: str, text: str) -> list[Event]:
    """Send one user message and return every event the turn produced, in order."""
    message = types.Content(role="user", parts=[types.Part(text=text)])
    # TODO (exercise 3): run the turn and collect its events.
    raise NotImplementedError("Exercise 3: write run_turn")


def final_text(events: list[Event]) -> str:
    """Return the text of the turn's final response, or "" if there isn't one."""
    # TODO (exercise 3)
    raise NotImplementedError("Exercise 3: write final_text")
