# Step 4: sessions, state, memory and context limits

**You will build** an agent that survives a restart, remembers a preference, and keeps long chats short.
**You will be able to explain** what an agent remembers, where it is stored, and what the model sees.

## 1. The concept

The model remembers nothing. On every call, ADK sends it the conversation again. So "memory" always
means: **something we stored, and chose to put back into the prompt.**

| | What it is | How long it lasts | Example |
|---|---|---|---|
| **Session** | One conversation: its events and state | Until you delete it | This chat |
| **State** | Small facts, as keys and values | Depends on the prefix | `user:contact_method` |
| **Memory** | A searchable copy of past sessions | Across sessions | "Last week you said..." |
| **Context** | What is sent to the model in one call | One call | Instruction + events + tools |

**The prefix decides who shares a state key:**

| Key | Shared by |
|---|---|
| `draft` | This session only |
| `user:contact_method` | All of this user's sessions |
| `app:holiday_notice` | All users of the app |
| `temp:raw_result` | This invocation only. Never saved |

**Change state through `tool_context.state`.** ADK then saves the change as part of an event (`state_delta`).
If you change a session that you loaded with `get_session`, only your copy changes. Nothing is saved.

**Compaction** keeps long chats short. After every few turns, a model writes a summary, and ADK sends that
instead of the old turns. The original events stay in the database. It costs one extra model call, and
details can get lost. So important facts belong in state or in your own database, not only in the chat.

**Memory can be out of date.** "Your order is in transit" was true last week. Use memory for what the
customer said, and tools for what is true now.

## 2. Predict (write in `notes/step-04.md`)

1. The customer says "contact me by SMS" in session s1. Does the agent know it in session s2? Why?
2. After compaction, are there more or fewer events in the database?
3. The process restarts in the middle of a chat, using `InMemoryRunner`. What is lost? What about refunds?

## 3. Code

### Exercise 1: `save_contact_method` in `preferences.py`

- Clean the value with `strip().lower()`.
- If it isn't in `CONTACT_METHODS`, return an error with code `INVALID_METHOD`. This value goes into the
  prompt later, so free text here would let a customer write to your agent's instruction.
- Save it in `tool_context.state[CONTACT_METHOD_KEY]`.
- Return `{"status": "success", "contact_method": method}`.

### Exercise 2: `build_runner` in `app.py`

- Create an `App` with `name=APP_NAME`, `root_agent=agent` and
  `events_compaction_config=EventsCompactionConfig(compaction_interval=..., overlap_size=...)`.
- Return a `Runner` with `app=...`, `session_service=SqliteSessionService(db_path)` and
  `memory_service=SqliteMemoryService(db_path)`.

### Exercise 3: memory

In `app.py`, `save_to_memory`:

- `await runner.session_service.get_session(app_name=..., user_id=..., session_id=...)`.
- If it is `None`, return `False`.
- Otherwise `await runner.memory_service.add_session_to_memory(session)` and return `True`.

In `agent.py`:

- `from google.adk.tools import load_memory`, then add `load_memory` and `save_contact_method` to the tools.
- Add to the instruction: when to use each tool, that memories can be out of date (use `lookup_order` for
  the current status), and this line:
  `Preferred contact method (empty if unknown): {user:contact_method?}`

ADK fills in `{user:contact_method?}` from state. The `?` means "leave it empty if it's missing". Without it,
ADK raises an error for every customer who has no preference yet.

```
pytest tests/test_step_04.py
```

## 4. Run it

Each command is a new process, so anything the agent remembers comes from `sessions.db`.

```
python scripts/chat.py "Where is order ORD-1002?"
python scripts/chat.py "What did it cost?"
python scripts/chat.py "Please contact me by SMS from now on"
python scripts/chat.py "Which items can I get a refund for?"
python scripts/chat.py --save-memory
python scripts/chat.py --session s2 "How do you contact me? And which order did I ask about last time?"
```

Watch the input tokens grow, then look for `summaries: 1` after the third turn.

The prompt changed, so run the evals again: `python -m evals.run`

## 5. Break it

1. Change the key to `"contact_method"`, without `user:`. What does session s2 know now?
2. Remove the `CONTACT_METHODS` check. What could a customer put into the instruction?
3. Remove the `?` from `{user:contact_method?}` and start as a new customer. What happens?

Undo each change before the next.

## 6. In production

| Here | In production |
|---|---|
| `SqliteSessionService` | `DatabaseSessionService` (Postgres) or `VertexAiSessionService` |
| `SqliteMemoryService` (keyword search) | `VertexAiMemoryBankService`, or your own vector search |
| Summary every 3 turns | `token_threshold` with `event_retention_size`: compact when the prompt gets big |
| We save to memory by hand | When a chat ends, or in a background job |

- **Two messages at once in one session:** `SqliteSessionService` raises `StaleSessionError` if the session
  changed after you loaded it. Handle one message at a time per session.
- **Privacy:** sessions and memories hold personal data. Plan how long to keep them and how to delete them.
  Deleting a session does not delete its copy in memory.

## 7. Interview questions

1. What is the difference between session, state and memory?
2. A chat reaches 200 turns. What do you do about cost and context limits?
3. What can go wrong with compaction, and how do you protect important facts?
4. How do you stop one customer from seeing another's memories?
5. You run three copies of the agent behind a load balancer. Where does the session live?
