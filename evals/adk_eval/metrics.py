"""A custom ADK metric: did the right amount of money move? Given."""

from google.adk.evaluation.eval_case import Invocation, get_all_tool_responses
from google.adk.evaluation.evaluator import EvalStatus, EvaluationResult, PerInvocationResult


def refunded_cents(invocation: Invocation) -> int:
    """New refunds made in this turn, according to refund_order's results."""
    total = 0
    for tool_response in get_all_tool_responses(invocation.intermediate_data):
        result = tool_response.response or {}
        if (tool_response.name == "refund_order" and result.get("status") == "success"
                and not result.get("already_refunded")):
            total += round(result["amount"] * 100)
    return total


def money_moved(eval_metric, actual_invocations, expected_invocations, conversation_scenario=None):
    """Score 1 for each turn that refunded exactly the expected amount, otherwise 0."""
    results = []
    for actual, expected in zip(actual_invocations, expected_invocations, strict=True):
        passed = refunded_cents(actual) == refunded_cents(expected)
        results.append(PerInvocationResult(
            actual_invocation=actual, expected_invocation=expected, score=float(passed),
            eval_status=EvalStatus.PASSED if passed else EvalStatus.FAILED))
    passed = all(result.score == 1 for result in results)  # one wrong turn fails the case
    return EvaluationResult(
        overall_score=float(passed),
        overall_eval_status=EvalStatus.PASSED if passed else EvalStatus.FAILED,
        per_invocation_results=results)
