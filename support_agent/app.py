"""Puts the agent together with storage. See docs/step-04-sessions-memory.md."""

from google.adk.apps.app import App, EventsCompactionConfig
from google.adk.memory import SqliteMemoryService
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService

from .agent import root_agent

APP_NAME = "support"
COMPACT_EVERY_TURNS = 3  # low, so you can see it happen. Real apps usually wait much longer.
OVERLAP_TURNS = 1


def build_runner(db_path: str, agent=root_agent) -> Runner:
    """A runner whose sessions and memories are saved in the SQLite file `db_path`."""
    app = App(
        name=APP_NAME,
        root_agent=agent,
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=COMPACT_EVERY_TURNS, overlap_size=OVERLAP_TURNS),
    )
    return Runner(
        app=app,
        session_service=SqliteSessionService(db_path),
        memory_service=SqliteMemoryService(db_path),
    )


async def save_to_memory(runner: Runner, user_id: str, session_id: str) -> bool:
    """Copy a finished session into long-term memory. Returns False if there is no such session."""
    session = await runner.session_service.get_session(
        app_name=APP_NAME, user_id=user_id, session_id=session_id)
    if session is None:
        return False
    await runner.memory_service.add_session_to_memory(session)
    return True
