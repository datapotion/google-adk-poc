"""Writes an email about an order, with a second agent checking every draft.

    python scripts/write_email.py ORD-1005
"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")  # before the model is chosen

from google.adk.runners import InMemoryRunner  # noqa: E402

from support_agent.email_writer import build_email_workflow  # noqa: E402
from support_agent.turn import run_turn  # noqa: E402


async def main(order_id: str, workflow=None) -> None:
    runner = InMemoryRunner(node=workflow or build_email_workflow(), app_name="support")
    session = await runner.session_service.create_session(app_name="support", user_id="customer-1")
    for event in await run_turn(runner, "customer-1", session.id, order_id):
        if event.author in ("writer", "critic") and event.content:
            print(f"\n--- {event.author}\n{''.join(p.text or '' for p in event.content.parts if not p.thought)}")
        elif event.output is not None:
            print(f"\n=== {event.node_info.path.rsplit('/', 1)[-1].split('@')[0]}\n{event.output}")
        if event.error_code:
            print(f"ERROR {event.error_code}: {event.error_message}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    asyncio.run(main(sys.argv[1]))
