"""Talks to the agent with saved sessions, so you can stop, start again and carry on.

    python scripts/chat.py "Where is ORD-1002?"           uses session s1
    python scripts/chat.py "And what did it cost?"        same session, new process
    python scripts/chat.py --session s2 "Hello"           another session
    python scripts/chat.py --session s1 --save-memory     copy session s1 into long-term memory
    python scripts/chat.py --user customer-2 "Hello"      another customer

Everything is stored in sessions.db. Delete that file to start again.
"""

import argparse
import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")  # before the agent is imported

from support_agent.app import APP_NAME, build_runner, save_to_memory  # noqa: E402
from support_agent.turn import final_text, run_turn  # noqa: E402


async def chat(runner, user_id: str, session_id: str, messages: list[str], save_memory: bool) -> None:
    where = {"app_name": APP_NAME, "user_id": user_id, "session_id": session_id}
    if messages and await runner.session_service.get_session(**where) is None:
        await runner.session_service.create_session(**where)
        print(f"(new session {session_id})")

    for text in messages:
        events = await run_turn(runner, user_id, session_id, text)
        print(f"\nUSER:  {text}")
        for event in events:
            for call in event.get_function_calls():
                print(f"TOOL:  {call.name}({call.args})")
            if event.error_code:
                print(f"ERROR: {event.error_code}: {event.error_message}")
        print(f"AGENT: {final_text(events)}")
        tokens = [event.usage_metadata.prompt_token_count for event in events if event.usage_metadata]
        print(f"input tokens per model call: {tokens}")

    session = await runner.session_service.get_session(**where)
    if session is None:
        print(f"No session {session_id} for {user_id}")
        return
    summaries = [event for event in session.events if event.actions.compaction]
    print(f"\nstored events: {len(session.events)}   summaries: {len(summaries)}   state: {session.state}")
    if summaries:
        parts = summaries[-1].actions.compaction.compacted_content.parts or []
        print("latest summary:", "".join(part.text for part in parts if part.text))
    if save_memory:
        print("saved to memory:", await save_to_memory(runner, user_id, session_id))


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("messages", nargs="*")
    parser.add_argument("--session", default="s1")
    parser.add_argument("--user", default="customer-1")
    parser.add_argument("--save-memory", action="store_true")
    args = parser.parse_args()
    if not args.messages and not args.save_memory:
        parser.error("give at least one message, or --save-memory")

    runner = build_runner(os.getenv("SESSIONS_DB", "sessions.db"))
    try:
        await chat(runner, args.user, args.session, args.messages, args.save_memory)
    finally:
        await runner.close()


if __name__ == "__main__":
    asyncio.run(main())
