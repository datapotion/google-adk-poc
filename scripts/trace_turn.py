"""Shows every event in a conversation. Each argument is one user turn, all in the same session.

    python scripts/trace_turn.py "Where is order ORD-1002?" "And what did it cost?"
"""

import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")  # must happen before the agent is imported: it reads MODEL_ROUTE

from google.adk.runners import InMemoryRunner  # noqa: E402

from support_agent.agent import root_agent  # noqa: E402
from support_agent.turn import reply_text, run_turn  # noqa: E402

USER_ID = "customer-1"


def show(number: int, event) -> None:
    final = "  <- final response" if event.is_final_response() and event.content else ""
    print(f"\n[{number}] author={event.author}{final}")
    for part in (event.content.parts if event.content else None) or []:
        if part.function_call:
            print(f"    TOOL CALL    {part.function_call.name}({json.dumps(part.function_call.args)})")
        elif part.function_response:
            print(f"    TOOL RESULT  {json.dumps(part.function_response.response)}")
        elif part.text:
            print(f"    {'THOUGHT' if part.thought else 'TEXT':<12} {part.text.strip()}")
    if event.author not in ("user", root_agent.name) and event.node_info.path:  # a workflow node
        node = event.node_info.path.rsplit("/", 1)[-1].split("@")[0]
        if event.output is not None:
            print(f"    NODE         {node} -> {json.dumps(event.output)}")
        if event.actions.route is not None:
            print(f"    ROUTE        {node} -> {event.actions.route}")
    if event.usage_metadata:
        usage = event.usage_metadata
        print(f"    tokens       in={usage.prompt_token_count} out={usage.candidates_token_count}")
    if event.error_code:
        print(f"    ERROR        {event.error_code}: {event.error_message}")


async def main(questions: list[str]) -> None:
    runner = InMemoryRunner(agent=root_agent, app_name="support")
    session = await runner.session_service.create_session(app_name="support", user_id=USER_ID)
    print(f"model: {getattr(root_agent.model, 'model', root_agent.model)}"
          f"  ({type(root_agent.canonical_model).__name__})")
    for question in questions:
        print(f"\n{'=' * 80}\nUSER: {question}")
        events = await run_turn(runner, USER_ID, session.id, question)
        for number, event in enumerate(events, start=1):
            show(number, event)
        model_calls = sum(1 for event in events if event.usage_metadata)
        print(f"\nmodel calls: {model_calls}\nANSWER: {reply_text(events)}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1:]))
