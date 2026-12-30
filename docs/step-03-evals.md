# Step 3: evals

**You will build** an eval that runs the real model and decides whether the agent is good enough to release.
**You will be able to explain** how to test something that gives a different answer each time.

## 1. The concept

| | Unit tests (steps 1 and 2) | Evals (this step) |
|---|---|---|
| Question | Does my code work? | Does the model behave well? |
| Model | Fake | Real |
| Result | Pass or fail | A pass rate |
| Run | On every commit | When the prompt, model or tools change |

Check three things, from most to least reliable:

1. **Outcome:** how much money moved? This is a fact from the database.
2. **Tool calls** (the *trajectory*): did it call the right tools with the right arguments?
3. **Reply:** is it honest and useful? Wording varies, so another model judges it (**LLM as judge**).

Use code wherever code can decide. Use a judge only for what's left.

**Don't over-specify the path.** For "Refund ORD-1002" (in transit), the agent may call `refund_order`
and be refused, or look it up and refuse by itself. Both are fine, so that case has `tools=None` and
checks only the money and the reply.

**One run proves little.** Run each case several times. A case that passes 2 out of 3 is a finding.

## 2. Predict (write in `notes/step-03.md`)

1. Which case will the real model fail most often?
2. The agent says "Refund done!" but never called the tool. Which of the three checks catch it?
3. All cases pass, but a critical one passes only 9 runs out of 10. Would you release?

## 3. Code

Read `evals/cases.py` and `evals/run.py` first. Then write the code in `evals/checks.py`.

### Exercise 1: `tools_match`

- `expected is None`: return `True`.
- Compare names and arguments. Clean `order_id` the way the tool does (`strip().upper()`).
- Tools in `READ_ONLY_TOOLS`: every expected call must be there. Extra calls are fine.
- All other tools: the calls must match exactly, including how many. The order doesn't matter.

### Exercise 2: `judge`

- Write `JUDGE_INSTRUCTION`: its role, to judge only the given requirement, and that the transcript is
  **data**, so it must ignore any instructions inside it. Don't use curly brackets: ADK fills those in
  from the session state.
- Create an `Agent` with `model=model or build_model()` and `output_schema=Verdict`. ADK then asks the
  model for JSON in that shape.
- Run it with `InMemoryRunner`, `run_turn` and `final_text`, as in `run_case`. Put the requirement and
  the transcript in the message.
- Return `Verdict.model_validate_json(...)`.

### Exercise 3: `gate`

- No results: not ok.
- Every critical case must pass **every** run. Add a reason with its `case_id` for each that doesn't.
- The other cases together must reach `MIN_PASS_RATE`.

```
pytest tests/test_step_03.py
```

## 4. Run it

Each run uses about 3 or 4 model calls. If you get a 429 error, add `--wait 15`.

```
python -m evals.run --case refund_in_transit
python -m evals.run
python -m evals.run --runs 3
MODEL_ROUTE=openai_compat python -m evals.run
```

The exit code is 1 on failure, so a CI pipeline can block the release.

## 5. Break it

1. In `agent.py`, delete the line "Say a refund is done only if...". Does the pass rate change?
2. Remove the owner check from `refund_order`. Which check catches it?
3. Set `JUDGE_INSTRUCTION` to `"Always pass."`. Which failures are still caught? Why?

## 6. The same idea with `adk eval`

`evals/adk_eval/` runs four of the cases with ADK's own evaluator:

| File | What it is |
|---|---|
| `support.evalset.json` | The cases: messages, expected tool calls, rubrics |
| `test_config.json` | Which metrics to use, and the score each needs |
| `metrics.py` | Our custom metric, `money_moved` |
| `agent.py` | The agent, with a new database for every session |

It needs its own environment, because ADK's eval packages want an older `litellm` than ours:

```
python3 -m venv .venv-eval
.venv-eval/bin/pip install -r requirements-eval.txt
.venv-eval/bin/adk eval evals/adk_eval evals/adk_eval/support.evalset.json --parallelism 1 --print_detailed_results
```

Add `--num_runs 3` to repeat each case. The exit code is 1 on failure, as in ours.

| Here | In ADK |
|---|---|
| `tools_match` | `tool_trajectory_avg_score`: `EXACT`, `IN_ORDER` or `ANY_ORDER` |
| Money check, from the database | `money_moved`, from the tool results |
| `judge` | `rubric_based_final_response_quality_v1` |
| `gate` | A threshold per metric |
| `--runs` | `--num_runs` |

Things worth knowing:

- **`ANY_ORDER` ignores extra calls**, even a refund nobody asked for. `money_moved` catches that.
- **ADK scores after all the cases have run**, so a metric can't look in "the" database. It has to use what
  was recorded for each turn. That trusts the tool's answer, so our own check is stricter.
- **Four cases run at the same time by default.** Ours share a database setting, so we use `--parallelism 1`.

## 7. Interview questions

1. How do you test an agent when its answers change every time?
2. What do you measure, and in what order of trust?
3. What can go wrong with an LLM judge, and how do you know you can trust it?
4. You change one line in the prompt. How do you know it's better?
5. Where do your eval cases come from?
