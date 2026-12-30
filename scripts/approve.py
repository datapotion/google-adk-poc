"""The reviewer's tool. It decides on refunds that are waiting, then wakes up the paused chat.

    python scripts/approve.py list
    python scripts/approve.py approve ORD-1005 --by dana
    python scripts/approve.py reject ORD-1005 --by dana
    python scripts/approve.py resume ORD-1005            wake the chat again, if that step failed

In production this is a page behind your staff login, and --by comes from that login.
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

from support_agent.app import build_runner  # noqa: E402
from support_agent.approvals import resume  # noqa: E402
from support_agent.services import get_approvals  # noqa: E402
from support_agent.turn import reply_text  # noqa: E402


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("action", choices=["list", "approve", "reject", "resume"])
    parser.add_argument("order_id", nargs="?", default="")
    parser.add_argument("--by", default="")
    args = parser.parse_args()
    store = get_approvals()

    if args.action == "list":
        for row in store.pending():
            print(f"{row['order_id']}  ${row['amount_cents'] / 100:.2f}  {row['user_id']}  "
                  f"session {row['session_id']}")
        print(f"{len(store.pending())} waiting")
        return

    order_id = args.order_id.strip().upper()
    if args.action in ("approve", "reject"):
        if not args.by:
            parser.error("say who decided, with --by")
        if not store.decide(order_id, args.action == "approve", args.by):
            sys.exit(f"No pending request for {order_id!r}. Was it already decided?")

    approval = store.get(order_id)
    if approval is None or approval["status"] == "pending":
        sys.exit(f"Nothing to resume for {order_id!r}")
    print(f"{order_id}: {approval['status']} by {approval['decided_by']}")

    runner = build_runner(os.getenv("SESSIONS_DB", "sessions.db"))
    try:
        events = await resume(runner, approval)
        print(f"AGENT (to {approval['user_id']}): {reply_text(events)}")
    finally:
        await runner.close()


if __name__ == "__main__":
    asyncio.run(main())
