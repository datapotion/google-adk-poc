"""Acceptance tests for step 5. They need no API key.

    pytest tests/test_step_05.py -k exercise_1
"""

import json
from types import SimpleNamespace

import pytest
from google.adk.runners import InMemoryRunner

from support_agent import refunds
from support_agent.agent import INSTRUCTION, root_agent
from support_agent.payments import FakePayments
from support_agent.planner import MAX_STEPS, build_plan_workflow
from support_agent.refund_store import RefundStore
from support_agent.refund_workflow import RefundRequest, check_order, refund_workflow
from support_agent.turn import run_turn
from tests.scripted_model import ScriptedModel, call_tool, say


@pytest.fixture
def payments(tmp_path, monkeypatch):
    path = str(tmp_path / "test.db")
    store, provider = RefundStore(path), FakePayments(path)
    monkeypatch.setattr(refunds, "get_store", lambda: store)
    monkeypatch.setattr(refunds, "get_payments", lambda: provider)
    return provider


def check(order_id):
    ctx = SimpleNamespace(user_id="customer-1", route=None)
    return ctx, check_order(RefundRequest(order_id=order_id), ctx)


async def run(runner, text):
    session = await runner.session_service.create_session(app_name="test", user_id="customer-1")
    return await run_turn(runner, "customer-1", session.id, text)


async def refund_with_agent(order_id):
    """The agent asks for one refund, using the step 5 graph. Returns the tool's result and the names of the nodes that ran."""
    model = ScriptedModel(model="scripted", replies=[call_tool("refund_order", order_id=order_id), say("ok")])
    agent = root_agent.clone(update={"model": model, "tools": [refund_workflow]})
    events = await run(InMemoryRunner(agent=agent, app_name="test"), "Refund please")
    result = [r.response for event in events for r in event.get_function_responses()][0]
    nodes = [event.node_info.path.rsplit("/", 1)[-1].split("@")[0]
             for event in events if event.output is not None]
    return result, nodes


async def run_plan(*steps):
    """Runs a fixed plan. Returns the message that the writer model received."""
    plan = json.dumps({"steps": [{"action": action, "order_id": order_id} for action, order_id in steps]})
    writer = ScriptedModel(model="scripted", replies=[say("ok")])
    workflow = build_plan_workflow(ScriptedModel(model="scripted", replies=[say(plan)]), writer)
    await run(InMemoryRunner(node=workflow, app_name="test"), "Please help")
    return json.loads(writer.requests[0][-1].parts[0].text)


# ---- Exercise 1: the check ---------------------------------------------------------------------
def test_exercise_1_small_refund_goes_to_pay():
    ctx, order = check(" ord-1001 ")
    assert ctx.route == "pay"
    assert order == {"order_id": "ORD-1001", "amount": 89.99, "currency": "USD"}


def test_exercise_1_large_refund_goes_to_review():
    ctx, order = check("ORD-1005")
    assert ctx.route == "review"
    assert order["order_id"] == "ORD-1005"


@pytest.mark.parametrize("order_id, error_code", [
    ("ORD-9999", "ORDER_NOT_FOUND"), ("ORD-1004", "ORDER_NOT_FOUND"), ("ORD-1002", "NOT_REFUNDABLE")])
def test_exercise_1_everything_else_is_refused(order_id, error_code):
    ctx, result = check(order_id)
    assert ctx.route == "refuse"
    assert result["status"] == "error"
    assert result["error_code"] == error_code


# ---- Exercise 2: the graph ---------------------------------------------------------------------
async def test_exercise_2_pays_a_small_refund(payments):
    result, nodes = await refund_with_agent("ORD-1001")
    assert nodes == ["check_order", "pay"]
    assert result["status"] == "success"
    assert payments.total_refunded_cents() == 8999


async def test_exercise_2_large_refund_moves_no_money(payments):
    result, nodes = await refund_with_agent("ORD-1005")
    assert nodes == ["check_order", "send_to_review"]
    assert result["status"] == "needs_review"
    assert payments.calls == 0


async def test_exercise_2_refused_order_never_reaches_pay(payments):
    result, nodes = await refund_with_agent("ORD-1004")
    assert nodes == ["check_order", "refuse"]
    assert result["error_code"] == "ORDER_NOT_FOUND"
    assert payments.calls == 0


def test_exercise_2_instruction_explains_needs_review():
    assert "needs_review" in INSTRUCTION


# ---- Exercise 3: plan-and-execute --------------------------------------------------------------
async def test_exercise_3_runs_every_step_in_order(payments):
    sent = await run_plan(("refund_order", "ORD-1001"), ("lookup_order", "ORD-1002"))
    assert sent["status"] == "success"
    assert [(r["action"], r["order_id"]) for r in sent["results"]] == [
        ("refund_order", "ORD-1001"), ("lookup_order", "ORD-1002")]
    assert sent["results"][0]["result"]["status"] == "success"
    assert sent["results"][1]["result"]["order"]["status"] == "in_transit"
    assert payments.total_refunded_cents() == 8999


async def test_exercise_3_plan_cannot_skip_the_refund_rules(payments):
    sent = await run_plan(("refund_order", "ORD-1005"), ("refund_order", "ORD-1004"))
    assert [r["result"]["status"] for r in sent["results"]] == ["needs_review", "error"]
    assert payments.calls == 0


async def test_exercise_3_too_many_steps_runs_none(payments):
    sent = await run_plan(*[("refund_order", "ORD-1001")] * (MAX_STEPS + 1))
    assert sent["status"] == "error"
    assert payments.calls == 0


async def test_exercise_3_unknown_action_is_rejected(payments):
    with pytest.raises(Exception, match="action"):
        await run_plan(("refund_order", "ORD-1001"), ("cancel_order", "ORD-1002"))
    assert payments.calls == 0
