"""Runs a conversation with one of the team patterns, so you can compare them. Each message is one turn.

    python scripts/team.py handoff    "Refund ORD-1001, and where is ORD-1002?" "Thanks. What did ORD-1002 cost?"
    python scripts/team.py supervisor "Refund ORD-1001, and where is ORD-1002?" "Thanks. What did ORD-1002 cost?"
    python scripts/team.py router     "Refund ORD-1001, and where is ORD-1002?" "Thanks. What did ORD-1002 cost?"
    python scripts/team.py single     "Refund ORD-1001, and where is ORD-1002?" "Thanks. What did ORD-1002 cost?"

"single" is the normal support agent, for comparison. Sessions are not saved, but refunds are (support.db).
"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")  # before the model is chosen

from google.adk.runners import InMemoryRunner  # noqa: E402
from google.adk.workflow import Workflow  # noqa: E402

from support_agent.agent import root_agent  # noqa: E402
from support_agent.team import build_handoff_team, build_router, build_supervisor_team  # noqa: E402
from support_agent.turn import reply_text, run_turn  # noqa: E402

PATTERNS = {
    "handoff": build_handoff_team,
    "supervisor": build_supervisor_team,
    "router": build_router,
    "single": lambda: root_agent,
}


async def main(team, messages: list[str]) -> None:
    kind = "node" if isinstance(team, Workflow) else "agent"
    runner = InMemoryRunner(app_name="support", **{kind: team})
    session = await runner.session_service.create_session(app_name="support", user_id="customer-1")
    total_calls = total_tokens = 0
    for message in messages:
        events = await run_turn(runner, "customer-1", session.id, message)
        print(f"\nUSER:  {message}")
        for event in events:
            for call in event.get_function_calls():
                print(f"  {event.author:<14} calls {call.name}({call.args})")
            if event.error_code:
                print(f"  ERROR {event.error_code}: {event.error_message}")
            text = "".join(p.text or "" for p in (event.content.parts if event.content else None) or [] if not p.thought)
            if text:
                print(f"  {event.author:<14} says  {text.strip()}")
        print(f"REPLY: {reply_text(events)}")
        tokens = [event.usage_metadata.prompt_token_count or 0 for event in events if event.usage_metadata]
        total_calls, total_tokens = total_calls + len(tokens), total_tokens + sum(tokens)
    print(f"\nmodel calls: {total_calls}   input tokens: {total_tokens}")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in PATTERNS:
        sys.exit(__doc__)
    asyncio.run(main(PATTERNS[sys.argv[1]](), sys.argv[2:]))
