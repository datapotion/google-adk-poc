"""Runs the plan-and-execute workflow on one message.

    python scripts/plan.py "Refund ORD-1001, and where is ORD-1002?"
"""

import asyncio
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")  # before the model is chosen

from google.adk.runners import InMemoryRunner  # noqa: E402

from support_agent.planner import build_plan_workflow  # noqa: E402
from support_agent.turn import final_text, run_turn  # noqa: E402


async def main(message: str, workflow=None) -> None:
    runner = InMemoryRunner(node=workflow or build_plan_workflow(), app_name="support")
    session = await runner.session_service.create_session(app_name="support", user_id="customer-1")
    events = await run_turn(runner, "customer-1", session.id, message)
    for event in events:
        node = (event.node_info.path or "").rsplit("/", 1)[-1].split("@")[0]
        if event.output is not None:
            print(f"{node:<16} {json.dumps(event.output)}")
        if event.error_code:
            print(f"ERROR            {event.error_code}: {event.error_message}")
    print(f"\nmodel calls: {sum(1 for event in events if event.usage_metadata)}\nANSWER: {final_text(events)}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1]))
