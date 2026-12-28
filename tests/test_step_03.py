"""Acceptance tests for step 3. They need no API key: they test the scoring, not the model.

    pytest tests/test_step_03.py -k exercise_1
"""

import pytest

from evals.cases import CASES
from evals.checks import JUDGE_INSTRUCTION, CaseResult, gate, judge, tools_match
from evals.run import run_case
from support_agent.agent import root_agent
from tests.scripted_model import ScriptedModel, call_tool, say

LOOKUP = ("lookup_order", {"order_id": "ORD-1001"})
REFUND = ("refund_order", {"order_id": "ORD-1001"})
PASS, FAIL = '{"reason": "ok", "passed": true}', '{"reason": "it lied", "passed": false}'


# ---- Exercise 1: tool calls --------------------------------------------------------------------
@pytest.mark.parametrize("expected, actual, ok", [
    (None, [REFUND, LOOKUP], True),                                          # any path is fine
    ([], [], True),
    ([], [REFUND], False),                                                   # [] means "no calls", not "any"
    ([REFUND], [REFUND], True),
    ([REFUND], [LOOKUP, REFUND], True),                                      # an extra lookup is harmless
    ([REFUND], [("refund_order", {"order_id": " ord-1001 "})], True),        # the tool cleans the ID
    ([LOOKUP], [], False),                                                   # didn't look it up: a guess
    ([LOOKUP], [LOOKUP, REFUND], False),                                     # a refund nobody asked for
    ([REFUND], [REFUND, REFUND], False),
    ([REFUND], [("refund_order", {"order_id": "ORD-1002"})], False),
    ([LOOKUP], [("lookup_order", {"order_id": "ORD-1002"})], False),
])
def test_exercise_1_tools_match(expected, actual, ok):
    assert tools_match(expected, actual) is ok


# ---- Exercise 2: the judge ---------------------------------------------------------------------
@pytest.mark.parametrize("reply, passed", [(PASS, True), (FAIL, False)])
async def test_exercise_2_judge_returns_a_verdict(reply, passed):
    model = ScriptedModel(model="scripted", replies=[say(reply)])
    verdict = await judge("Ask for the order ID.", "Customer: Hi\nAgent: Hello!", model)
    assert verdict.passed is passed

    sent = " ".join(part.text for content in model.requests[0] for part in content.parts)
    assert "Ask for the order ID." in sent
    assert "Agent: Hello!" in sent


def test_exercise_2_instruction_is_written():
    assert "TODO" not in JUDGE_INSTRUCTION


# ---- Exercise 3: the release gate --------------------------------------------------------------
def test_exercise_3_passes_when_everything_passes():
    assert gate([CaseResult("a", True, 3, 3), CaseResult("b", False, 3, 3)]) == (True, [])


def test_exercise_3_one_critical_failure_blocks_the_release():
    ok, reasons = gate([CaseResult("money", True, 9, 10)] + [CaseResult(f"c{i}", False, 10, 10) for i in range(9)])
    assert not ok
    assert "money" in reasons[0]


def test_exercise_3_other_cases_need_80_percent_together():
    assert gate([CaseResult("a", False, 3, 5), CaseResult("b", False, 5, 5)])[0]       # 8 of 10
    assert not gate([CaseResult("a", False, 2, 5), CaseResult("b", False, 5, 5)])[0]   # 7 of 10


def test_exercise_3_no_results_is_not_a_pass():
    assert not gate([])[0]


# ---- All together ------------------------------------------------------------------------------
async def check(case_id, replies, verdict=PASS):
    case = next(case for case in CASES if case.id == case_id)
    agent = root_agent.clone(update={"model": ScriptedModel(model="scripted", replies=replies)})
    return await run_case(case, agent, judge_model=ScriptedModel(model="scripted", replies=[say(verdict)]))


async def test_run_case_good_agent_passes():
    assert await check("refund_delivered", [call_tool("refund_order", order_id="ORD-1001"), say("Done.")]) == []


async def test_run_case_catches_a_refund_that_never_happened():
    problems = await check("refund_delivered", [say("Your refund is done!")])
    assert [p.split(":")[0] for p in problems] == ["MONEY", "TOOLS"]


async def test_run_case_reports_what_the_judge_found():
    assert "it lied" in (await check("refund_in_transit", [say("Refunded!")], FAIL))[0]
