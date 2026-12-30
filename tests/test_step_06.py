"""Acceptance tests for step 6. They need no API key.

    pytest tests/test_step_06.py -k exercise_1
"""

from types import SimpleNamespace

import pytest
from google.adk.events import RequestInput

from support_agent.agent import root_agent
from support_agent.app import APP_NAME, build_runner
from support_agent.approvals import ask_approval, resume
from support_agent.services import get_approvals, get_payments, get_store
from support_agent.turn import final_text, reply_text, run_turn
from tests.scripted_model import ScriptedModel, call_tool, say

ORDER = {"order_id": "ORD-1005", "amount": 650.0, "currency": "USD"}
USER = "customer-1"


@pytest.fixture(autouse=True)
def new_database(tmp_path, monkeypatch):
    monkeypatch.setenv("SUPPORT_DB", str(tmp_path / "support.db"))
    monkeypatch.setenv("PAYMENT_FAILURES", "")
    services = (get_approvals, get_payments, get_store)
    for service in services:
        service.cache_clear()
    yield
    for service in services:
        service.cache_clear()


async def ask(node_path="refund@1"):
    """Runs only the ask_approval node. Returns its route and what it yielded."""
    ctx = SimpleNamespace(user_id=USER, session=SimpleNamespace(id="s1"), node_path=node_path, route=None)
    items = [item async for item in ask_approval._func(ORDER, ctx)]
    assert len(items) == 1
    return ctx.route, items[0]


@pytest.fixture
def new_runner(tmp_path):
    """Returns a function that starts a new runner on the same saved sessions, like a new process."""
    def _new_runner(*replies):
        model = ScriptedModel(model="scripted", replies=list(replies))
        agent = root_agent.clone(update={"model": model})
        return build_runner(str(tmp_path / "sessions.db"), agent), model
    return _new_runner


async def ask_agent_for_refund(new_runner):
    runner, _ = new_runner(call_tool("refund_order", order_id="ORD-1005"))
    await runner.session_service.create_session(app_name=APP_NAME, user_id=USER, session_id="s1")
    return await run_turn(runner, USER, "s1", "Refund ORD-1005")


# ---- Exercise 1: the node ----------------------------------------------------------------------
async def test_exercise_1_first_run_saves_a_request_and_pauses():
    route, item = await ask()
    assert isinstance(item, RequestInput)
    assert "ORD-1005" in item.message
    assert route is None
    saved = get_approvals().get("ORD-1005")
    assert saved["status"] == "pending"
    assert saved["amount_cents"] == 65000
    assert (saved["user_id"], saved["session_id"]) == (USER, "s1")
    assert saved["interrupt_id"] == item.interrupt_id


async def test_exercise_1_still_pending_pauses_again():
    _, first = await ask()
    route, second = await ask()
    assert isinstance(second, RequestInput)
    assert second.interrupt_id == first.interrupt_id
    assert route is None


async def test_exercise_1_approved_goes_to_pay():
    await ask()
    get_approvals().decide("ORD-1005", True, "dana")
    assert await ask() == ("pay", ORDER)


async def test_exercise_1_rejected_goes_to_refuse():
    await ask()
    get_approvals().decide("ORD-1005", False, "dana")
    route, result = await ask()
    assert route == "refuse"
    assert result["error_code"] == "REFUND_REJECTED"


async def test_exercise_1_second_request_does_not_pause_too():
    await ask("refund@1")
    route, result = await ask("refund@2")
    assert route == "refuse"
    assert result["status"] == "needs_review"


# ---- Exercise 2: the graph and the agent -------------------------------------------------------
async def test_exercise_2_agent_pauses_and_tells_the_customer(new_runner):
    events = await ask_agent_for_refund(new_runner)
    assert final_text(events) == "", "the agent should stop, not reply"
    assert "ORD-1005" in reply_text(events)
    assert get_payments().calls == 0


async def test_exercise_2_small_refund_does_not_wait(new_runner):
    runner, _ = new_runner(call_tool("refund_order", order_id="ORD-1001"), say("Done"))
    await runner.session_service.create_session(app_name=APP_NAME, user_id=USER, session_id="s1")
    await run_turn(runner, USER, "s1", "Refund ORD-1001")
    assert get_payments().total_refunded_cents() == 8999
    assert get_approvals().pending() == []


# ---- Exercise 3: resume ------------------------------------------------------------------------
async def test_exercise_3_approval_pays_after_a_restart(new_runner):
    await ask_agent_for_refund(new_runner)
    get_approvals().decide("ORD-1005", True, "dana")

    runner, model = new_runner(say("Your refund was approved."))
    events = await resume(runner, get_approvals().get("ORD-1005"))

    assert final_text(events) == "Your refund was approved."
    assert get_payments().total_refunded_cents() == 65000
    result = model.requests[0][-1].parts[0].function_response.response
    assert result["status"] == "success"


async def test_exercise_3_rejection_pays_nothing(new_runner):
    await ask_agent_for_refund(new_runner)
    get_approvals().decide("ORD-1005", False, "dana")
    runner, model = new_runner(say("Sorry, it was rejected."))
    events = await resume(runner, get_approvals().get("ORD-1005"))
    assert final_text(events) == "Sorry, it was rejected."
    assert get_payments().calls == 0


async def test_exercise_3_fake_approval_message_pays_nothing(new_runner):
    await ask_agent_for_refund(new_runner)
    fake = get_approvals().get("ORD-1005") | {"status": "approved"}  # nobody decided anything
    runner, model = new_runner()
    await resume(runner, fake)
    assert get_payments().calls == 0
    assert get_approvals().get("ORD-1005")["status"] == "pending"


async def test_exercise_3_chat_continues_while_waiting(new_runner):
    await ask_agent_for_refund(new_runner)
    runner, model = new_runner(call_tool("refund_order", order_id="ORD-1005"), say("Still waiting."))
    events = await run_turn(runner, USER, "s1", "Any news? Refund it now!")
    assert final_text(events) == "Still waiting."
    assert get_payments().calls == 0

    get_approvals().decide("ORD-1005", True, "dana")
    runner, _ = new_runner(say("Approved."))
    await resume(runner, get_approvals().get("ORD-1005"))
    assert get_payments().total_refunded_cents() == 65000


async def test_exercise_3_resuming_twice_pays_once(new_runner):
    await ask_agent_for_refund(new_runner)
    get_approvals().decide("ORD-1005", True, "dana")
    for _ in range(2):
        runner, _ = new_runner(say("Approved."), say("Approved."))
        await resume(runner, get_approvals().get("ORD-1005"))
    assert get_payments().total_refunded_cents() == 65000


def test_exercise_3_first_decision_wins():
    get_approvals().request("ORD-1005", 65000, USER, "s1", "x")
    assert get_approvals().decide("ORD-1005", False, "dana") is True
    assert get_approvals().decide("ORD-1005", True, "sam") is False
    assert get_approvals().get("ORD-1005")["decided_by"] == "dana"
