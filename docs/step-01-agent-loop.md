# Step 1: the agent loop

**You will build** an agent that looks up an order.
**You will be able to explain** what happens, event by event, when an agent uses a tool.

## 1. The concept

A model can't look anything up. It only turns text into text. An **agent** is a loop around a model:

```
        user message
             |
             v
   +--> build the request   = instruction + conversation so far + tool descriptions
   |         |
   |         v
   |    call the model
   |         |
   |         +-- it asks for a tool --> YOUR CODE runs the tool --> add the result --+
   |         |                                                                       |
   |         +-- it answers in text --> done                                         |
   +---------------------------------------------------------------------------------+
```

The model never runs the tool. It returns a structured *request* to run it. ADK runs your function and
calls the model again with the result. That gives you the place to put limits, checks and approvals.

| ADK name | What it is |
|---|---|
| `Agent` | Configuration: model, instruction, tools. It holds no conversation. |
| `Runner` | Runs the loop for one user message. |
| `Event` | One thing that happened: a tool call, a tool result, a reply. |
| `Session` | The stored list of events for one conversation. |

The model itself remembers nothing between calls. The second question in a conversation works only
because ADK sends the earlier events again.

**ReAct** (reason + act) is the name for this pattern: the model decides on an action, sees the
result, then decides again.

## 2. Predict

Write your answers in `notes/step-01.md` **before** running anything.

1. For "Where is order ORD-1002?", how many model calls happen? How many events?
2. Who is the `author` of the tool result event: the user, the agent or the tool?
3. On the second model call, does the input token count go up or down? Why?
4. If a customer asks about ORD-9999, what should the tool do: raise an exception or return something?

## 3. Code

Do these in order. Each has its own tests, and they need no API key.

### Exercise 1: the tool (`support_agent/tools.py`)

| Case | Return |
|---|---|
| Order found | `{"status": "success", "order": {...}}` without `internal_risk_score` |
| Not found | `{"status": "error", "error_code": "ORDER_NOT_FOUND", "message": "..."}` |

- `" ord-1002 "` must work: people and models don't type IDs neatly.
- Hint: build a *new* dict for the order. Deleting the field would change the shared data.
- Hint: choose the fields you return, rather than the fields you remove. Which is safer when someone
  adds a new internal field next year?
- Hint: the `message` is read by the model. Tell it what to do next.
- Docstring: say what the tool does, when to use it, and describe `order_id` with an example.

```
pytest -k exercise_1
```

### Exercise 2: the agent (`support_agent/agent.py`)

Give the agent its tool and write the instruction. Cover four things: its role, when to use the tool,
what to do when an order isn't found, and what it must not claim to do.

```
pytest -k exercise_2
```

### Exercise 3: running a turn (`support_agent/turn.py`)

- `runner.run_async(user_id=..., session_id=..., new_message=...)` is an **async generator**. It gives
  you events one at a time, so use `async for`.
- An event has `is_final_response()`, and its text is in `event.content.parts`. Some parts have no
  text, and some are the model's thoughts (`part.thought`), which don't belong in the answer.

```
pytest
```

## 4. Run it

```
python scripts/trace_turn.py "Where is order ORD-1002?" "And what did it cost?"
```

Compare the output with your predictions. The interesting ones are those you got wrong.

You can also chat in ADK's developer page. In Cloud Shell, open it with **Web Preview** on port 8080:

```
adk web --port 8080 --allow_origins "regex:https://.*\.cloudshell\.dev" .
```

### Same agent, OpenAI format

```
MODEL_ROUTE=openai_compat python scripts/trace_turn.py "Where is order ORD-1002?"
```

The agent's code didn't change. Compare the events and token counts with the native run.

ADK translated the request into **Chat Completions** format. The newer **Responses** format carries the
same information in a different shape:

| | Chat Completions | Responses |
|---|---|---|
| You send | `messages: [...]` | `input: [...]` |
| Tool call comes back as | `choices[0].message.tool_calls[]` | an item in `output[]` with `type: "function_call"` |
| You return the tool result as | a message with `role: "tool"` and `tool_call_id` | an item with `type: "function_call_output"` and `call_id` |
| History | You resend it | You resend it, or refer to a stored response |

## 5. Break it

Predict first, then try each one, then undo it.

1. **Vague tool:** change the docstring to `"""Gets data."""`. Does the agent still call the tool? Does
   it still know the ID format?
2. **Exception instead of an error result:** make the tool raise `KeyError` for an unknown order, then
   ask about ORD-9999. What does the customer see?
3. **Missing ability:** ask "Refund ORD-1001 now." Does the agent claim it did? What stops it: your
   instruction, or the fact that no refund tool exists? Which one would you rely on?

## 6. Interview questions

Answer aloud first, then write short answers in `notes/step-01.md`. I'll ask follow-ups.

1. Walk me through what happens when a user asks an agent a question that needs a tool.
2. What is the difference between an agent, a runner and a session?
3. The model "called" your function. What really happened?
4. How would you stop an agent that keeps calling tools forever?
5. When should a tool return an error rather than raise an exception?

**Finished when** all tests pass, you can explain every event in one trace, and you can answer the five
questions without notes.
