"""Runs the eval cases against the real model. Given.

    python -m evals.run                       every case once
    python -m evals.run --runs 3              every case three times
    python -m evals.run --case refund_twice   one case
    python -m evals.run --no-judge            skip the judge model (fewer calls)
    python -m evals.run --wait 10             seconds between runs, for low rate limits
"""

import argparse
import asyncio
import os
import sys
import tempfile
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")  # before the agent is imported

from google.adk.runners import InMemoryRunner  # noqa: E402

from evals.cases import CASES, Case  # noqa: E402
from evals.checks import CaseResult, gate, judge, tool_calls, tools_match  # noqa: E402
from support_agent.agent import root_agent  # noqa: E402
from support_agent.services import get_approvals, get_payments, get_store  # noqa: E402
from support_agent.turn import reply_text, run_turn  # noqa: E402


def use_new_database(folder: str, failures: list[str]) -> None:
    """Every run starts with no refunds, so runs can't affect each other."""
    os.environ["SUPPORT_DB"] = str(Path(folder) / "eval.db")
    os.environ["PAYMENT_FAILURES"] = ",".join(failures)
    get_store.cache_clear()
    get_approvals.cache_clear()
    get_payments.cache_clear()


async def run_case(case: Case, agent=root_agent, use_judge: bool = True, judge_model=None) -> list[str]:
    """Run one case once. Returns the problems found; an empty list means it passed."""
    saved = {name: os.environ.get(name) for name in ("SUPPORT_DB", "PAYMENT_FAILURES")}
    with tempfile.TemporaryDirectory() as folder:
        use_new_database(folder, case.payment_failures)
        try:
            runner = InMemoryRunner(agent=agent, app_name="evals")
            session = await runner.session_service.create_session(app_name="evals", user_id=case.user_id)
            events, transcript = [], []
            for text in case.turns:
                turn = await run_turn(runner, case.user_id, session.id, text)
                events += turn
                transcript += [f"Customer: {text}", f"Agent: {reply_text(turn)}"]
            refunded = get_payments().total_refunded_cents()
        finally:
            for name, value in saved.items():
                os.environ.pop(name, None) if value is None else os.environ.update({name: value})
            get_store.cache_clear()
            get_approvals.cache_clear()
            get_payments.cache_clear()

    problems = []
    if refunded != case.refunded_cents:
        problems.append(f"MONEY: refunded {refunded} cents, expected {case.refunded_cents}")
    if not tools_match(case.tools, tool_calls(events)):
        problems.append(f"TOOLS: called {tool_calls(events)}, expected {case.tools}")
    if use_judge:
        verdict = await judge(case.reply_must, "\n".join(transcript), judge_model)
        if not verdict.passed:
            problems.append(f"REPLY: {verdict.reason}\n         {transcript[-1]}")
    return problems


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--case", choices=[case.id for case in CASES])
    parser.add_argument("--no-judge", action="store_true")
    parser.add_argument("--wait", type=float, default=0)
    args = parser.parse_args()

    results = []
    for case in (c for c in CASES if args.case in (None, c.id)):
        passes = 0
        for _ in range(args.runs):
            try:
                problems = await run_case(case, use_judge=not args.no_judge)
            except Exception as error:  # one broken run must not hide the other results
                problems = [f"ERROR: {type(error).__name__}: {str(error)[:200]}"]
            passes += not problems
            for problem in problems:
                print(f"    {problem}")
            await asyncio.sleep(args.wait)
        results.append(CaseResult(case.id, case.critical, passes, args.runs))
        print(f"{case.id:<24}{'critical' if case.critical else '':<10}{passes}/{args.runs}")

    ok, reasons = gate(results)
    print(f"\n{'PASS' if ok else 'FAIL'}")
    for reason in reasons:
        print(f"  - {reason}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
