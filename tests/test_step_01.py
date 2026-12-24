"""Acceptance tests for step 1. They need no API key.

    pytest -k exercise_1        one exercise
    pytest                      everything
"""

import copy
import inspect
from types import SimpleNamespace

from google.adk.runners import InMemoryRunner

from support_agent.agent import INSTRUCTION, root_agent
from support_agent.orders import ORDERS
from support_agent.tools import lookup_order
from support_agent.turn import final_text, run_turn
from tests.scripted_model import ScriptedModel, call_tool, say

CUSTOMER = SimpleNamespace(user_id="customer-1")  # stands in for ToolContext


# ---- Exercise 1: the tool ----------------------------------------------------------------------
def test_exercise_1_finds_an_order():
    result = lookup_order("ORD-1002", CUSTOMER)
    assert result["status"] == "success"
    assert result["order"]["item"] == "Standing desk"
    assert result["order"]["amount"] == 420.00


def test_exercise_1_accepts_untidy_ids():
    assert lookup_order("  ord-1002 ", CUSTOMER)["status"] == "success"


def test_exercise_1_hides_internal_fields_without_changing_the_data():
    before = copy.deepcopy(ORDERS)
    assert "internal_risk_score" not in lookup_order("ORD-1001", CUSTOMER)["order"]
    assert ORDERS == before


def test_exercise_1_returns_an_error_the_model_can_act_on():
    result = lookup_order("ORD-9999", CUSTOMER)
    assert result["status"] == "error"
    assert result["error_code"] == "ORDER_NOT_FOUND"
    assert result["message"]


def test_exercise_1_docstring_is_written():
    doc = inspect.getdoc(lookup_order) or ""
    assert "TODO" not in doc
    assert "order_id" in doc, "describe the argument, including its format"


# ---- Exercise 2: the agent ---------------------------------------------------------------------
def test_exercise_2_agent_has_an_instruction_and_the_tool():
    assert "TODO" not in INSTRUCTION
    assert lookup_order in root_agent.tools


# ---- Exercise 3: running a turn ----------------------------------------------------------------
async def start(replies):
    model = ScriptedModel(model="scripted", replies=replies)
    agent = root_agent.clone(update={"model": model, "tools": [lookup_order]})
    runner = InMemoryRunner(agent=agent, app_name="test")
    session = await runner.session_service.create_session(app_name="test", user_id="customer-1")
    return model, runner, session


async def test_exercise_3_collects_every_event_in_order():
    model, runner, session = await start(
        [call_tool("lookup_order", order_id="ORD-1002"), say("It is in transit.")])
    events = await run_turn(runner, "customer-1", session.id, "Where is ORD-1002?")

    assert len(events) == 3
    assert events[0].get_function_calls()[0].name == "lookup_order"
    assert events[1].get_function_responses()[0].response["status"] == "success"
    assert final_text(events) == "It is in transit."
    assert len(model.requests) == 2, "one tool call means two model calls"


async def test_exercise_3_second_turn_sees_the_first():
    model, runner, session = await start([say("Hello!"), say("You said hi.")])
    await run_turn(runner, "customer-1", session.id, "hi")
    await run_turn(runner, "customer-1", session.id, "what did I say?")

    sent = [part.text for content in model.requests[1] for part in content.parts]
    assert sent == ["hi", "Hello!", "what did I say?"]


def test_exercise_3_final_text_without_a_final_response():
    assert final_text([]) == ""
