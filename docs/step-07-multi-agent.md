# Step 7: multi-agent patterns and reflection

**You will build** the same support team in three ways, and an email writer that checks its own work.
**You will be able to explain** handoff, supervisor, router and reflection, what each one costs, and when a
single agent is the better choice.

Contents: [1. Why split an agent](#1-why-split-an-agent) · [2. The three patterns](#2-the-three-patterns) ·
[3. Comparing them](#3-comparing-them) · [4. Reflection](#4-reflection) · [5. Predict](#5-predict) ·
[6. Code](#6-code) · [7. Run it](#7-run-it) · [8. Break it](#8-break-it) ·
[9. In production](#9-in-production) · [10. Interview questions](#10-interview-questions)

---

## 1. Why split an agent

Until now one agent has done everything. It has one instruction and five tools: `lookup_order`,
`refund_order`, `refund_status`, `save_contact_method` and `load_memory`. That works well.

Now imagine that the store grows. The same agent must also handle deliveries, invoices, product questions and
complaints. It has 40 tools and a three-page instruction. Three things go wrong:

1. **It picks the wrong tool more often.** Every tool's name and description is sent on every model call, and
   many of them look alike.
2. **Rules get in each other's way.** A rule written for refunds changes how the agent answers a product question.
3. **Nobody can change it safely.** Every edit to the big instruction can break something in another area, so
   every change needs all the evals.

The answer is **specialists**: agents with a short instruction and only the tools they need. Our team has two:

| Specialist | Tools | Job |
|---|---|---|
| `orders_agent` | `lookup_order` | Status, item and price of an order |
| `refunds_agent` | `refund_order`, `refund_status` | Makes refunds, and answers questions about them |

Once you have specialists, somebody must decide **which one gets the message**, and somebody must **talk to the
customer**. The three patterns are three answers to those two questions.

### When not to split

A team is not better by default. Each split costs you:

- **Model calls.** Somebody has to choose the specialist, and that is usually one more call.
- **Time.** Those calls run one after another while the customer waits.
- **Context.** Information gets lost when one agent passes work to another. This is the most common cause of
  strange answers in multi-agent systems.
- **Debugging.** A wrong answer now has more places to come from.

So start with one agent, and split when you have a reason that you can name:

- The tools are too many, and your evals show that the agent picks the wrong one.
- Parts need **different permissions**. For example, only one agent may have the tool that moves money.
- Parts need **different models**, such as a cheap one for simple questions.
- **Different teams** own the parts and want to release them separately.

None of these is true for our agent yet. That is why `agent.py` stays a single agent, and the team lives in its
own file, `team.py`, for you to compare.

---

## 2. The three patterns

### Handoff: the specialist takes over

Like a hotel reception. You say what you need, they put you through, and from then on you talk to that person.

```
turn 1   customer ──> front_desk ──transfer──> orders_agent ──> customer
turn 2   customer ───────────────────────────> orders_agent ──> customer
```

**How it works in ADK.** You give an agent some `sub_agents` with `mode="chat"`. ADK then adds a tool called
`transfer_to_agent` by itself. The model calls it with the name of a specialist, and ADK continues the same turn
with that specialist. The events look like this:

```
front_desk     calls transfer_to_agent(agent_name="orders_agent")
orders_agent   calls lookup_order(order_id="ORD-1002")
orders_agent   says  "Your standing desk is in transit."
```

**What the specialist sees.** The whole conversation. What the front desk did is included as a quoted
transcript ("this is what another agent did"), so the specialist doesn't think that it did it itself.

**What happens on the next message.** ADK looks in the session for the agent that replied last, and starts
with that one. So "And what did it cost?" goes straight to `orders_agent`, without the front desk.

**Good for** longer conversations about one topic, where the specialist needs to ask questions.

**Weak at** messages with two topics. The front desk can transfer to only one agent at a time. The specialist
must then notice that a part is left and transfer again, and it often doesn't. The customer can also get stuck
with the wrong specialist, or be passed back and forth.

### Supervisor: specialists as tools

Like a project manager. You only ever talk to them. They ask the experts, and then write you one answer.

```
customer ──> supervisor ──> refunds_agent ──> supervisor ──> orders_agent ──> supervisor ──> customer
```

**How it works in ADK.** Again you give an agent some `sub_agents`, but with `mode="single_turn"`. ADK now turns
each specialist into a **tool** with one argument, `request`. The supervisor calls it as it would call
`lookup_order`, and the specialist's answer comes back as the tool result:

```
supervisor     calls orders_agent(request="What is the status of ORD-1002?")
orders_agent   calls lookup_order(order_id="ORD-1002")
orders_agent   says  "ORD-1002 is in transit."              <- goes to the supervisor
supervisor     says  "Your standing desk is on its way!"    <- goes to the customer
```

This is also called **agent as a tool**. It is the same idea as your step 5 workflow, which is also used as a
tool. The difference is what is inside: fixed code there, a model here.

**What the specialist sees.** Only the text in `request`. Not the conversation, not the customer's own words. If
the customer writes "what did it cost?" and the supervisor sends exactly that, the specialist has no idea which
order is meant. That is why `SUPERVISOR_INSTRUCTION` says to include the order ID and everything else it needs.

**What happens on the next message.** It always goes to the supervisor.

**Good for** requests that need several specialists, and for one consistent voice towards the customer.

**Weak at** cost and speed. Every question needs a call to choose the specialist and another one to write the
reply. The supervisor can also change the meaning while it rewrites the specialist's answer.

### Router: code sends the message

Like a phone menu: "for orders press 1, for refunds press 2".

```
customer ──> classifier ──> pick_specialist ──┬─ orders ──> orders_agent ──> customer
             (a model)      (your code)       ├─ refunds ─> refunds_agent ─> customer
                                              └─ other ───> fixed text ────> customer
```

**How it works in ADK.** It is a `Workflow`, as in step 5. The first node is an agent with
`output_schema=Topic`, so it can only answer `orders`, `refunds` or `other`. Then your code sets `ctx.route`, and
the graph picks the next node.

```
classifier     says  {"topic": "orders"}
orders_agent   calls lookup_order(order_id="ORD-1002")
orders_agent   says  "Your standing desk is in transit."
```

**How is it different from a supervisor?** In both, a model chooses. But the classifier can do nothing else: it
has no tools, it doesn't talk to the customer, and it chooses only once. That makes it cheap, easy to test and
easy to replace, for example with a small model or with plain keyword rules.

**What the specialist sees.** Only the text that `pick_specialist` returns, which is the current message. In our
version, "What did it cost?" as a second message reaches the specialist with nothing before it.

**Good for** large numbers of messages with one clear topic each.

**Weak at** messages with two topics, because it picks only one, and at follow-up questions. In a real system you
fix the second problem by also sending the last few messages, or a summary, to the classifier and the specialist.

---

## 3. Comparing them

| | Handoff | Supervisor | Router |
|---|---|---|---|
| Who chooses the specialist | The front desk's model | The supervisor's model | A classifier, then code |
| Who replies to the customer | The specialist | The supervisor | The specialist |
| What the specialist sees | The whole conversation | Only the `request` text | Only the current message |
| The next message goes to | The same specialist | The supervisor | The classifier |
| Two topics in one message | Weak | Good | Answers only one |
| Follow-up questions | Good | Good, if the supervisor adds the context | Weak, unless you add history |
| In ADK | `mode="chat"` | `mode="single_turn"` | `Workflow` with routes |

### What it costs

Expected model calls for "Where is ORD-1002?" and then "What did it cost?", if each specialist makes one tool
call per question:

| | First question | Second question | Why |
|---|---|---|---|
| Single agent | 2 | 1 to 2 | Ask for the tool, write the reply. The price may already be in the chat |
| Handoff | 3 | 1 to 2 | One extra call to transfer, but only the first time |
| Supervisor | 4 | up to 4 | Two extra calls per question: choose, and write the final reply |
| Router | 3 | 1 to 3 | One extra call to classify, every time. The specialist may only ask which order you mean |

A real model can differ from this, so check it when you run section 7.

Model calls are not the whole cost. A specialist has a shorter instruction and fewer tools, so each of its calls
can be cheaper than a call to one very large agent. With our small agent you save almost nothing. With 40 tools
you might.

### Descriptions are the routing logic

In a handoff or a supervisor team, no code says "refunds go to `refunds_agent`". The model decides by reading each
specialist's **`description`**, as it does with a tool's docstring. The `instruction` is different: only the
specialist itself sees it.

- `description` is for the **other** agents: when should you send work to me?
- `instruction` is for **the agent itself**: how should I do my work?

A vague description such as "Helps customers" means wrong routing. You will try this in section 8.

### How to choose

1. Does one agent work well enough? Then keep it.
2. Is each message about one clear topic, in large numbers? **Router**.
3. Does one request often need several specialists, or must there be one voice? **Supervisor**.
4. Does a specialist need a long conversation with the customer? **Handoff**.
5. Are the steps always the same? Then you don't need a team. Use a **workflow**, as in step 5.

Real systems mix them. For example, a router in front, a supervisor for complex cases, and a workflow for money.

### What about the refund rules?

They don't change in any pattern. All three teams use the same `refund_order` tool, and inside it `check_order`
still checks the owner, the status and the $200 limit. A wrong transfer can give a poor answer, but it can't pay
out money. This is the most important design idea in this step: **put safety in the tools, not in the team.**

The pause from step 6 also works inside the handoff and supervisor teams. ADK saves which agent was waiting and
continues there. The tests check this.

---

## 4. Reflection

The first three patterns split the work by topic. **Reflection** is about quality: check the work before anyone
sees it.

In step 5 the agent wrote "We'll update you once the review is complete!". It sounded friendly, but nothing in the
system would have sent that update. An invented promise like this is easy to miss when you write, and much easier
to spot when your only job is to compare the text with the facts.

So we use two agents and a loop:

```
gather_facts ──> writer ──> critic ──┬─ passed ─────────> ready to send
(your code)        ^                 ├─ failed 3 times ─> a person looks at it
                   │                 └─ failed ─┐
                   └──── with the problem ──────┘
```

A run can look like this:

```
round 1   writer:  "Your $650 refund will arrive by Friday."
          critic:  passed=false, "The facts don't say that it will arrive by Friday."
round 2   writer:  "Your $650 refund is waiting for a review. No money has been refunded yet."
          critic:  passed=true
```

Four design choices make this work:

1. **The facts come from code.** `gather_facts` reads them with `lookup_order` and `refund_status`. If a model
   collected them, the critic would compare the email with facts that might be wrong too.
2. **The critic gets the facts as well.** Without them it can only judge whether the email sounds good, and
   invented promises sound very good.
3. **The critic must name the problem.** "Failed" alone doesn't help the writer. In `Review`, `problem` comes
   before `passed`, so the model explains first and decides afterwards. You used the same trick for the judge in
   step 3.
4. **Code stops the loop.** The two agents could disagree forever. After `MAX_ROUNDS` the result is
   `needs_person`, and the last bad draft is **not** sent.

**How is this different from the judge in step 3?** The judge runs in your evals, before a release, and measures
the agent. The critic runs in production, on every email, and changes the result.

**Is it worth it?** Every round costs two model calls, where a normal answer costs one. Use it where a mistake is
expensive and a few seconds don't matter, such as emails, contracts or generated code. For a live chat it is
usually too slow.

---

## 5. Predict

Write your answers in `notes/step-07.md` before you run anything.

1. "Refund ORD-1001, and where is ORD-1002?" Which pattern answers only half of it, and why?
2. After a handoff, the customer asks a second question. Which agent answers it?
3. You use the router, and your second message is only "What did it cost?" What does the specialist know?

---

## 6. Code

### Already done for you: `refund_status`

In your step 6 run, "Any news on my refund?" made the agent call `refund_order` again. Your code stopped a second
payment, but a question should never reach for the tool that moves money.

`refund_status.py` now has a **read-only** tool for this. The support agent uses it, and the new eval case
`refund_news` fails if the agent calls `refund_order` twice.

Also given in `team.py`: all the instructions, and `build_specialists(model, mode)`, which creates the two
specialists. It makes new ones on every call, because in ADK an agent can have only one parent.

### Exercise 1: `build_handoff_team` and `build_supervisor_team` in `team.py`

Both functions return one `Agent`, and both start with this line, so that the tests can pass in a fake model:

```python
model = model or build_model()
```

Then create the agent:

| | Handoff | Supervisor |
|---|---|---|
| `name` | `"front_desk"` | `"supervisor"` |
| `model` | `model` | `model` |
| `instruction` | `FRONT_DESK_INSTRUCTION` | `SUPERVISOR_INSTRUCTION` |
| `sub_agents` | `build_specialists(model, "chat")` | `build_specialists(model, "single_turn")` |

Notice how little code differs. The `mode` decides whether a specialist takes over the chat or acts as a tool.

### Exercise 2: the router in `team.py`

**`pick_specialist(node_input, ctx)`** runs after the classifier. `node_input` is a `Topic`.

1. Set `ctx.route` to the topic.
2. Return the customer's own message as a string. You find it in `ctx.user_content.parts`, where each part may
   have a `text`. Join them.

Step 2 matters, because the next node receives whatever this one returns. Without it, the specialist would never
see what the customer wrote.

**`build_router(model)`** returns a `Workflow`:

1. Start with the same `model = ...` line.
2. Create an `Agent` with `name="classifier"`, `CLASSIFIER_INSTRUCTION` and `output_schema=Topic`.
3. Get the specialists: `orders_agent, refunds_agent = build_specialists(model, "single_turn")`.
4. Return a `Workflow` with `name="support_router"` and one entry in `edges`: `START`, then the classifier, then
   `pick_specialist`, then a dict that maps `"orders"`, `"refunds"` and `"other"` to a node. For `"other"`, use
   `say_what_we_do`, which is given.

The shape is the same as your step 5 graph: `(START, first_node, second_node, {route: node, ...})`.

### Exercise 3: `write_until_good` in `email_writer.py`

`writer` and `critic` are agents, and `facts` is a dict. Start with `draft` and `problem` both set to `"none"`.
Then, for each round from 1 to `MAX_ROUNDS`:

1. **Write.** `draft = await ctx.run_node(writer, text)`. The text contains the facts (use `json.dumps(facts)`),
   the last draft and the last problem.
2. **Check.** `await ctx.run_node(critic, text)`. The text contains the facts and the new draft. Turn the result
   into a `Review` with `Review.model_validate(...)`.
3. **Passed?** Return `{"status": "ready", "rounds": <this round>, "email": draft}`.
4. **Failed?** Save `review.problem`, so that the next round can use it.

After the loop, return `{"status": "needs_person", "rounds": MAX_ROUNDS, "problem": problem}`.

`ctx.run_node` is what you used in step 5 to run the refund graph from the planner. It also runs agents.

### Test it

```
pytest tests/test_step_07.py -k exercise_1
pytest tests/test_step_07.py -k exercise_2
pytest tests/test_step_07.py -k exercise_3
pytest tests/test_step_07.py
```

---

## 7. Run it

### Compare the patterns

This runs the same two messages through the single agent and each team:

```
for p in single handoff supervisor router; do
  echo "######## $p"; rm -f support.db
  python scripts/team.py $p "Refund ORD-1001, and where is ORD-1002?" "What did it cost?"
done
```

For each pattern, write in your notes:

- Did it answer **both** parts of the first message?
- Which agent replied to the second message, and did it know which order you meant?
- How many model calls and input tokens did it need?

### Reflection

```
rm -f support.db
python scripts/write_email.py ORD-1005
```

You see the facts, then every draft and every check. A good model may pass in the first round. Section 8 shows how
to see more rounds.

### Evals

```
python -m evals.run
```

The support agent has a new tool, so run all the cases again. Look at `refund_news` first.

---

## 8. Break it

Undo each change before you go on.

1. **Vague descriptions.** In `build_specialists`, change both descriptions to `"Helps customers."` and run the
   handoff again. Does the right specialist get the message? What does the front desk have left to go on?
2. **Lost context.** In `SUPERVISOR_INSTRUCTION`, remove the sentence that begins "That agent sees only the text".
   Then run the supervisor with `"Where is ORD-1002?" "What did it cost?"`. Look at the `request` in the output. Is
   the order ID still in it?
3. **A blind critic.** In `write_until_good`, don't send the facts to the critic. Then add this line to
   `WRITER_INSTRUCTION`: `Always promise that the money arrives on Friday.` Does the critic catch it? Now send the
   facts again. What changes, and how many rounds does it take?

---

## 9. In production

- **Permissions belong to tools, not to agents.** Never rely on "only the refunds agent can do that". The tool
  itself must check who is asking and what is allowed.
- **Set a limit on model calls.** Agents can transfer a customer back and forth, or keep calling each other.
  `RunConfig(max_llm_calls=...)` stops a run that doesn't end.
- **Agents trust each other too much.** One agent's output is the next one's input. If a customer's message or a
  document contains a hidden instruction, it can travel through the team. Step 9 comes back to this.
- **Test the routing on its own.** It is a classification task. Collect real messages with the right topic, and
  measure how often it is correct. A wrong route makes everything after it wrong.
- **Record which agent did what.** Every ADK event has an `author`. When an answer is wrong, first check who got
  the message, and then what text they received. The cause is often there, and not in the specialist's instruction.
- **Check in code first.** Reflection is not proof: the critic is also a model, and can share the writer's blind
  spots. Amounts, order IDs and dates can be compared in code, which is cheaper and always works. Use the critic
  for what code can't judge.

### ADK names that you will meet

| Name | What it is now |
|---|---|
| `SequentialAgent`, `ParallelAgent`, `LoopAgent` | Deprecated in ADK 2 in favour of `Workflow`. Common in older code and in interviews |
| `AgentTool(agent)` | The older way to use an agent as a tool. ADK 2 prefers a sub-agent with `mode="single_turn"` |

There is a practical reason for the second one. `AgentTool` runs the agent in a separate session that is thrown
away afterwards. If something inside it pauses for an approval, as in step 6, it can't be resumed. A `single_turn`
sub-agent runs in the parent's session, so it can.

---

## 10. Interview questions

1. Handoff or supervisor: how do you choose?
2. When is one agent better than several?
3. A specialist gives a wrong answer because it lacks context. How do you find and fix that?
4. How do you stop agents from calling each other forever?
5. When is reflection worth the cost, and how can it fail?
