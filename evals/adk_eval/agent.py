"""The support agent, wrapped for `adk eval`. Given.

The only change is that every new session gets its own empty database, so one case's refund can't
affect the next. This lives here, not in support_agent, because production must never do it.
Cases must run one at a time (--parallelism 1), because the database is chosen for the whole process.
"""

import os
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")  # before the agent is imported

from support_agent.agent import root_agent as support_agent  # noqa: E402
from support_agent.services import get_approvals, get_payments, get_store  # noqa: E402

_folder = tempfile.TemporaryDirectory()
_seen_sessions: set[str] = set()


def use_new_database_for_new_sessions(callback_context) -> None:
    session_id = callback_context.session.id
    if session_id in _seen_sessions:
        return
    _seen_sessions.add(session_id)
    os.environ["SUPPORT_DB"] = str(Path(_folder.name) / f"{len(_seen_sessions)}.db")
    get_store.cache_clear()
    get_approvals.cache_clear()
    get_payments.cache_clear()


root_agent = support_agent.clone(update={"before_agent_callback": use_new_database_for_new_sessions})
