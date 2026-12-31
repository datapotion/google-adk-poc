"""Acceptance tests for step 7. They need no API key.

    pytest tests/test_step_07.py -k exercise_1
"""

import json
from types import SimpleNamespace

import pytest
from google.adk.runners import InMemoryRunner
from google.adk.workflow import Workflow

from support_agent.agent import INSTRUCTION, root_agent
from support_agent.approvals import resume
from support_agent.email_writer import MAX_ROUNDS, build_email_workflow
from support_agent.refund_status import refund_status
from support_agent.services import get_approvals, get_payments, get_store
from support_agent.team import build_handoff_team, build_router, build_supervisor_team
from support_agent.turn import final_text, reply_text, run_turn
from tests.scripted_model import ScriptedModel, call_tool, say

USER = "customer-1"
CTX = SimpleNamespace(user_id=USER)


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


async def start(build, *replies):
    """Builds a team whose agents all share one fake model. Returns the runner and the model."""
    model = ScriptedModel(model="scripted", replies=list(replies))
    team = build(model)
    kind = "node" if isinstance(team, Workflow) else "agent"
    runner = InMemoryRunner(app_name="test", **{kind: team})
    await runner.session_service.create_session(app_name="test", user_id=USER, session_id="s1")
    return runner, model


def speakers(events):
    """Which agents wrote text or called tools, in order."""
    return [event.author for event in events if event.content and event.content.role == "model"
            and "adk_request_input" not in [call.name for call in event.get_function_calls()]]


def seen_by(request) -> str:
    """All the text one model call received."""
    return "\n".join(part.text or "" for content in request for part in content.parts)


# ---- Given: the read-only status tool ----------------------------------------------------------
def test_given_refund_status_follows_the_refund():
    assert refund_status("ORD-1005", CTX)["refund"] == "not_requested"
    get_approvals().request("ORD-1005", 65000, USER, "s1", "x")
    assert refund_status(" ord-1005 ", CTX)["refund"] == "waiting_for_review"
    get_approvals().decide("ORD-1005", True, "dana")
    assert refund_status("ORD-1005", CTX)["refund"] == "not_confirmed"
    get_store().start("ORD-1005", 65000)
    get_store().mark_succeeded("ORD-1005", "RF-1")
    assert refund_status("ORD-1005", CTX) == {"status": "success", "refund": "paid", "refund_id": "RF-1"}


def test_given_refund_status_hides_other_customers():
    assert refund_status("ORD-1004", CTX) == refund_status("ORD-9999", CTX)
    assert refund_status("ORD-1004", CTX)["error_code"] == "ORDER_NOT_FOUND"


def test_given_support_agent_has_the_status_tool():
    assert refund_status in root_agent.tools
    assert "refund_status" in INSTRUCTION


# ---- Exercise 1: handoff and supervisor --------------------------------------------------------
async def test_exercise_1_handoff_specialist_answers_the_customer():
    runner, _ = await start(build_handoff_team,
                            call_tool("transfer_to_agent", agent_name="orders_agent"),
                            call_tool("lookup_order", order_id="ORD-1002"), say("In transit."))
    events = await run_turn(runner, USER, "s1", "Where is ORD-1002?")
    assert speakers(events) == ["front_desk", "orders_agent", "orders_agent"]
    assert final_text(events) == "In transit."


async def test_exercise_1_handoff_specialist_keeps_the_conversation():
    runner, model = await start(build_handoff_team,
                                call_tool("transfer_to_agent", agent_name="orders_agent"),
                                say("In transit."), say("$420."))
    await run_turn(runner, USER, "s1", "Where is ORD-1002?")
    events = await run_turn(runner, USER, "s1", "What did it cost?")
    assert speakers(events) == ["orders_agent"], "the front desk should not be asked again"
    assert "ORD-1002" in seen_by(model.requests[-1]), "the specialist should see the earlier messages"


async def test_exercise_1_supervisor_writes_the_reply():
    runner, model = await start(build_supervisor_team,
                                call_tool("orders_agent", request="Status of ORD-1002"),
                                call_tool("lookup_order", order_id="ORD-1002"), say("in transit"),
                                say("Your desk is on its way."))
    events = await run_turn(runner, USER, "s1", "I'm so angry! Where is ORD-1002?")
    assert speakers(events) == ["supervisor", "orders_agent", "orders_agent", "supervisor"]
    assert final_text(events) == "Your desk is on its way."
    assert "Status of ORD-1002" in seen_by(model.requests[1])
    assert "angry" not in seen_by(model.requests[1]), "a specialist sees only what the supervisor sends"


async def test_exercise_1_supervisor_can_use_two_specialists():
    runner, _ = await start(build_supervisor_team,
                            call_tool("refunds_agent", request="Refund ORD-1001"),
                            call_tool("refund_order", order_id="ORD-1001"), say("refunded"),
                            call_tool("orders_agent", request="Status of ORD-1002"),
                            call_tool("lookup_order", order_id="ORD-1002"), say("in transit"),
                            say("Refunded, and your desk is on its way."))
    events = await run_turn(runner, USER, "s1", "Refund ORD-1001, and where is ORD-1002?")
    assert final_text(events) == "Refunded, and your desk is on its way."
    assert get_payments().total_refunded_cents() == 8999


@pytest.mark.parametrize("build, first", [
    (build_handoff_team, call_tool("transfer_to_agent", agent_name="refunds_agent")),
    (build_supervisor_team, call_tool("refunds_agent", request="Refund ORD-1005"))])
async def test_exercise_1_approval_still_works_inside_a_team(build, first):
    runner, _ = await start(build, first, call_tool("refund_order", order_id="ORD-1005"),
                            say("Approved."), say("Approved."))
    events = await run_turn(runner, USER, "s1", "Refund ORD-1005")
    assert "ORD-1005" in reply_text(events)
    assert get_payments().calls == 0

    get_approvals().decide("ORD-1005", True, "dana")
    events = await resume(runner, get_approvals().get("ORD-1005"))
    assert final_text(events) == "Approved."
    assert get_payments().total_refunded_cents() == 65000


# ---- Exercise 2: router ------------------------------------------------------------------------
async def test_exercise_2_router_picks_one_specialist():
    runner, model = await start(build_router, say('{"topic": "refunds"}'),
                                call_tool("refund_order", order_id="ORD-1001"), say("Refunded."))
    events = await run_turn(runner, USER, "s1", "Refund ORD-1001")
    assert speakers(events) == ["classifier", "refunds_agent", "refunds_agent"]
    assert "Refund ORD-1001" in seen_by(model.requests[1]), "the specialist needs the customer's message"
    assert final_text(events) == "Refunded."
    assert get_payments().total_refunded_cents() == 8999


async def test_exercise_2_other_topics_need_no_specialist():
    runner, model = await start(build_router, say('{"topic": "other"}'))
    events = await run_turn(runner, USER, "s1", "Write me a poem")
    assert "orders and refunds" in final_text(events)
    assert len(model.requests) == 1


async def test_exercise_2_unknown_topic_runs_nothing():
    runner, model = await start(build_router, say('{"topic": "free_money"}'))
    with pytest.raises(Exception, match="topic"):
        await run_turn(runner, USER, "s1", "Refund ORD-1001")
    assert len(model.requests) == 1


# ---- Exercise 3: reflection --------------------------------------------------------------------
def review(problem, passed):
    return say(json.dumps({"problem": problem, "passed": passed}))


async def write_email(drafts, reviews):
    writer = ScriptedModel(model="scripted", replies=[say(draft) for draft in drafts])
    critic = ScriptedModel(model="scripted", replies=reviews)
    runner, _ = await start(lambda _: build_email_workflow(writer, critic))
    events = await run_turn(runner, USER, "s1", "ORD-1005")
    result = [event.output for event in events if isinstance(event.output, dict) and "rounds" in event.output][-1]
    return result, writer, critic


async def test_exercise_3_good_draft_is_checked_once():
    result, writer, critic = await write_email(["Hello"], [review("none", True)])
    assert result == {"status": "ready", "rounds": 1, "email": "Hello"}
    assert "Office chair" in seen_by(writer.requests[0]), "the writer needs the facts"
    checked = seen_by(critic.requests[0])
    assert "Hello" in checked and "Office chair" in checked, "the critic needs the facts and the email"


async def test_exercise_3_problem_goes_back_to_the_writer():
    result, writer, _ = await write_email(
        ["Paid by Friday!", "It is being reviewed."],
        [review("Friday is not in the facts", False), review("none", True)])
    assert result == {"status": "ready", "rounds": 2, "email": "It is being reviewed."}
    second = seen_by(writer.requests[1])
    assert "Friday is not in the facts" in second and "Paid by Friday!" in second


async def test_exercise_3_stops_and_asks_a_person():
    result, writer, critic = await write_email(["bad"] * 9, [review("still wrong", False)] * 9)
    assert result == {"status": "needs_person", "rounds": MAX_ROUNDS, "problem": "still wrong"}
    assert len(writer.requests) == len(critic.requests) == MAX_ROUNDS
