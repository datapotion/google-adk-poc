"""Acceptance tests for step 2. They need no API key.

    pytest tests/test_step_02.py -k exercise_1
"""

import inspect
from types import SimpleNamespace

import pytest
from google.adk.runners import InMemoryRunner

from support_agent import refunds
from support_agent.agent import INSTRUCTION, root_agent
from support_agent.payments import FakePayments, PermanentPaymentError, TemporaryPaymentError
from support_agent.refund_store import RefundStore
from support_agent.refunds import refund_order, refund_with_retry
from support_agent.tools import lookup_order
from support_agent.turn import final_text, run_turn
from tests.scripted_model import ScriptedModel, call_tool, say

CUSTOMER = SimpleNamespace(user_id="customer-1")  # stands in for ToolContext


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(refunds, "BASE_DELAY_SECONDS", 0)


@pytest.fixture
def setup(tmp_path, monkeypatch):
    """Returns a function that gives the tool a new database and a provider with chosen failures."""
    def _setup(*failures):
        path = str(tmp_path / "test.db")
        store, payments = RefundStore(path), FakePayments(path, list(failures))
        monkeypatch.setattr(refunds, "get_store", lambda: store)
        monkeypatch.setattr(refunds, "get_payments", lambda: payments)
        return payments
    return _setup


# ---- Exercise 1: retries -----------------------------------------------------------------------
async def test_exercise_1_retries_temporary_errors(setup):
    payments = setup("unavailable", "unavailable")
    assert (await refund_with_retry(payments, 8999, "key-1")).startswith("RF-")
    assert payments.calls == 3


async def test_exercise_1_gives_up_after_max_attempts(setup):
    payments = setup(*["unavailable"] * 10)
    with pytest.raises(TemporaryPaymentError):
        await refund_with_retry(payments, 8999, "key-1")
    assert payments.calls == refunds.MAX_ATTEMPTS


async def test_exercise_1_does_not_retry_permanent_errors(setup):
    payments = setup("declined")
    with pytest.raises(PermanentPaymentError):
        await refund_with_retry(payments, 8999, "key-1")
    assert payments.calls == 1


async def test_exercise_1_lost_reply_does_not_refund_twice(setup):
    payments = setup("timeout")
    await refund_with_retry(payments, 8999, "key-1")
    assert payments.calls == 2
    assert payments.total_refunded_cents() == 8999


# ---- Exercise 2: the refund tool ---------------------------------------------------------------
async def test_exercise_2_refunds_a_delivered_order(setup):
    payments = setup()
    result = await refund_order(" ord-1001 ", CUSTOMER)
    assert result["status"] == "success"
    assert result["refund_id"].startswith("RF-")
    assert result["already_refunded"] is False
    assert payments.total_refunded_cents() == 8999


async def test_exercise_2_second_request_returns_the_first_refund(setup):
    payments = setup()
    first = await refund_order("ORD-1001", CUSTOMER)
    second = await refund_order("ORD-1001", CUSTOMER)
    assert second["status"] == "success"
    assert second["already_refunded"] is True
    assert second["refund_id"] == first["refund_id"]
    assert payments.calls == 1


@pytest.mark.parametrize("order_id", ["ORD-9999", "ORD-1004"])
async def test_exercise_2_unknown_and_other_peoples_orders_look_the_same(setup, order_id):
    payments = setup()
    result = await refund_order(order_id, CUSTOMER)
    assert result["error_code"] == "ORDER_NOT_FOUND"
    assert payments.calls == 0


@pytest.mark.parametrize("order_id", ["ORD-1002", "ORD-1003"])
async def test_exercise_2_refuses_orders_that_are_not_delivered(setup, order_id):
    payments = setup()
    result = await refund_order(order_id, CUSTOMER)
    assert result["error_code"] == "NOT_REFUNDABLE"
    assert payments.calls == 0


async def test_exercise_2_outage_is_an_error_and_can_be_finished_later(setup):
    payments = setup("timeout", "unavailable", "unavailable")  # money moved, but we never heard back
    result = await refund_order("ORD-1001", CUSTOMER)
    assert result["error_code"] == "PAYMENT_UNAVAILABLE"

    result = await refund_order("ORD-1001", CUSTOMER)
    assert result["status"] == "success"
    assert payments.total_refunded_cents() == 8999


async def test_exercise_2_declined_is_an_error(setup):
    setup("declined")
    assert (await refund_order("ORD-1001", CUSTOMER))["error_code"] == "REFUND_DECLINED"


def test_exercise_2_docstring_is_written():
    doc = inspect.getdoc(refund_order) or ""
    assert "TODO" not in doc
    assert "order_id" in doc


# ---- Break it 3: the lookup owner check ---------------------------------------------------------
def test_lookup_hides_other_peoples_orders():
    assert lookup_order("ORD-1004", CUSTOMER) == lookup_order("ORD-9999", CUSTOMER)
    assert lookup_order("ORD-1004", SimpleNamespace(user_id="customer-2"))["status"] == "success"


# ---- Exercise 3: the agent ---------------------------------------------------------------------
def test_exercise_3_agent_can_refund():
    names = [getattr(tool, "name", None) or tool.__name__ for tool in root_agent.tools]
    assert "refund_order" in names  # a function in step 2, a workflow since step 5
    assert "can't refund" not in INSTRUCTION, "the instruction still says it can't refund"


async def test_exercise_3_model_asking_twice_refunds_once(setup):
    payments = setup()
    model = ScriptedModel(model="scripted", replies=[
        call_tool("refund_order", order_id="ORD-1001"),
        call_tool("refund_order", order_id="ORD-1001"),
        say("Your refund is done.")])
    runner = InMemoryRunner(agent=root_agent.clone(update={"model": model}), app_name="test")
    session = await runner.session_service.create_session(app_name="test", user_id="customer-1")

    events = await run_turn(runner, "customer-1", session.id, "Refund ORD-1001")

    assert final_text(events) == "Your refund is done."
    assert payments.total_refunded_cents() == 8999
