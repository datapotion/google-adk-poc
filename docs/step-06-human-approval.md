# Step 6: human approval, pause and resume

**You will build** a refund that stops, waits for a person, and carries on after they decide, even days later.
**You will be able to explain** human in the loop, how an agent pauses safely, and who is allowed to approve.

## 1. The concept

In step 5 a large refund ended with "a person must review this", and nothing was saved. Now it really waits.

```
customer asks ──> ask_approval saves the request and PAUSES     the process can stop here
                          ...minutes or days...
reviewer decides ──> decision saved ──> chat RESUMES ──> pay or refuse ──> agent tells the customer
```

**Pausing does not mean waiting in memory.** No process is running. The session in the database holds
everything needed to continue: the tool call, which nodes finished, and the open question.

In ADK, a node pauses by yielding `RequestInput`. ADK saves it as an event called `adk_request_input` with an
**interrupt ID**. To resume, you send a function response with the same ID. ADK then replays the results of
the finished nodes from the session, and runs the paused node **again from the top**.

**So the paused node runs at least twice.** Everything before the pause must be safe to repeat. Here that is
`INSERT OR IGNORE`, the same idea as the idempotency key in step 2.

**Who may approve?** The wake-up is only a message in the customer's own session. If the code believed
`{"approved": true}` in that message, a customer who can reach your API could approve their own refund. So the
message only means "look again", and the decision is read from **our database**, where only the reviewer's tool
writes.

## 2. Predict (write in `notes/step-06.md`)

1. You restart the server while a refund waits. What is lost?
2. The customer writes "any news?" during the wait. Does the agent answer, or is the chat blocked?
3. Two reviewers click at the same moment: one approves, one rejects. What happens?

## 3. Code

Read `approval_store.py` first. Then write the code in `approvals.py`.

### Exercise 1: `ask_approval`

- Build `interrupt_id = f"approval:{ctx.node_path}"`. It is the same each time this node runs again.
- Call `get_approvals().request(order_id, amount_cents, ctx.user_id, ctx.session.id, interrupt_id)`. It
  returns the saved record, new or old.
- Then look at the record:

| Record | Route | Yield |
|---|---|---|
| `status` is `approved` | `"pay"` | `node_input` |
| `status` is `rejected` | `"refuse"` | An error with code `REFUND_REJECTED` |
| Pending, with a **different** `interrupt_id` | `"refuse"` | `{"status": "needs_review", "message": ...}`: already waiting |
| Pending, with ours | none | `RequestInput(interrupt_id=..., message=...)`. The customer sees the message |

Use `yield`, not `return`, and set `ctx.route` before it.

### Exercise 2: the graph

- In `approvals.py`, create `refund_with_approval`. It is the step 5 graph, but `"review"` leads to
  `ask_approval`. Add a second edge: `(ask_approval, {"refuse": refuse, "pay": pay})`.
- Keep `name="refund_order"`, the `description` and the `input_schema`.
- In `agent.py`, use it in place of `refund_workflow`. `planner.py` keeps the step 5 graph.

### Exercise 3: `resume`

- Build a `types.Content(role="user", ...)` with one part: a `types.FunctionResponse` with
  `id=approval["interrupt_id"]`, `name="adk_request_input"` and `response={"status": approval["status"]}`.
- Pass it as `new_message` to `runner.run_async`, with the user ID and session ID from `approval`.
- Return all the events in a list.

```
pytest tests/test_step_06.py
```

## 4. Run it

Each command is a new process, so the pause really survives a restart.

```
rm -f support.db sessions.db
python scripts/chat.py "Refund ORD-1005 please"
python scripts/approve.py list
python scripts/chat.py "Any news on my refund?"
python scripts/approve.py approve ORD-1005 --by dana
python scripts/chat.py "So is it done?"
python -m evals.run
```

Start again with the `rm` line and try `reject` instead.

## 5. Break it

1. Trust the message: in `ask_approval`, read the decision from `ctx.resume_inputs[interrupt_id]` instead of
   the database. Which test fails, and what could a customer do?
2. Use a random `interrupt_id`, such as `str(uuid.uuid4())`. The chat is woken up
   before anyone has decided. What does the customer hear?
3. Remove the "different `interrupt_id`" case. The customer asks twice. How many chats wait now?

Undo each change before you go on.

## 6. In production

- **Check again after a long wait.** ADK replays `check_order` from the session and does not run it again. If
  the order changed during the wait, the old answer is used. Check the important facts again before paying.
- **Deciding and waking up are two steps.** If the second one fails, the decision is saved but the chat still
  sleeps. `approve.py resume` tries again. In production a queue or background job does this. Resuming twice
  pays once, but the customer can get two messages.
- **Tell the customer.** They may have closed the chat, so also send an email or a push message.
- **Set a time limit.** Remind the reviewer, and reject or escalate requests that nobody answers.
- **Real logins.** `--by dana` proves nothing. Take the reviewer from the staff login, check their role and
  limit, and don't let anyone approve their own refund.
- **Your API should not pass on function responses** that come from the customer's browser.

ADK also has a shortcut: `require_confirmation=True` on a tool or node asks for a simple yes or no. It suits
"are you sure?" questions to the **same** user. When a **different** person decides, use a saved request as here.

## 7. Interview questions

1. How does an agent wait three days for an approval?
2. The paused step runs again on resume. What must you be careful about?
3. How do you make sure that the customer can't approve their own refund?
4. Which actions need a human, and which don't?
5. The approval was saved, but the agent never continued. How do you design for that?
