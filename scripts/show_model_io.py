"""Shows exactly what ADK gives the model connector and what comes back, for every model call.

    python scripts/show_model_io.py "Where is order ORD-1002?"

Each argument is one user turn, all in the same session. Order data is printed too, so use this for
learning and debugging, not on real customer data.
"""

import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")  # must happen before the agent is imported

from google.adk.runners import InMemoryRunner  # noqa: E402

from support_agent.agent import root_agent  # noqa: E402
from support_agent.turn import run_turn  # noqa: E402

USER_ID = "customer-1"
call_number = 0


def as_json(value) -> str:
    return json.dumps(value.model_dump(mode="json", exclude_none=True), indent=2, ensure_ascii=False)


def show_request(callback_context, llm_request) -> None:
    """ADK calls this just before each model call. Returning None means "carry on"."""
    global call_number
    call_number += 1
    print(f"\n{'=' * 30} MODEL CALL {call_number}: REQUEST {'=' * 30}")
    print(as_json(llm_request))


def show_response(callback_context, llm_response) -> None:
    """ADK calls this just after each model call. Returning None keeps the response unchanged."""
    print(f"\n{'=' * 30} MODEL CALL {call_number}: RESPONSE {'=' * 29}")
    print(as_json(llm_response))


async def main(questions: list[str]) -> None:
    # A copy, so the real agent stays unchanged.
    agent = root_agent.clone(update={
        "before_model_callback": show_request,
        "after_model_callback": show_response,
    })
    runner = InMemoryRunner(agent=agent, app_name="support")
    session = await runner.session_service.create_session(app_name="support", user_id=USER_ID)
    for question in questions:
        await run_turn(runner, USER_ID, session.id, question)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1:]))
