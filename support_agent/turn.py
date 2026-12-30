"""Runs one user turn through ADK's Runner."""

from google.adk.events import Event
from google.adk.runners import Runner
from google.genai import types


async def run_turn(runner: Runner, user_id: str, session_id: str, text: str) -> list[Event]:
    """Send one user message and return every event the turn produced, in order."""
    message = types.Content(role="user", parts=[types.Part(text=text)])
    all_events: list[Event] = []
    async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=message):
        all_events.append(event)
    return all_events


def final_text(events: list[Event]) -> str:
    """Return the text of the turn's final response, or "" if there isn't one."""
    for event in reversed(events):
        if event.is_final_response() and event.content:
            parts = event.content.parts or []
            return "".join(part.text for part in parts if part.text and not part.thought)
    return ""


def reply_text(events: list[Event]) -> str:
    """What the customer should see: the final response, or the message of a pause."""
    text = final_text(events)
    for event in events:
        for call in event.get_function_calls():
            if call.name == "adk_request_input" and not text:
                text = call.args.get("message") or ""
    return text
