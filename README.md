# Support and refund agent (Google ADK)

A customer support agent built step by step with Google ADK 2.x. It runs on Python, SQLite and a
Gemini API key, with no cloud infrastructure.

| Step | Topic | Status |
|---|---|---|
| 1 | [Agent loop, events, tool calling](docs/step-01-agent-loop.md) | done |
| 2 | [Refund tools: errors, retries, idempotency](docs/step-02-refund-tools.md) | done |
| 3 | [Unit tests and evaluation](docs/step-03-evals.md) | done |
| 4 | [Sessions, state, memory, context limits](docs/step-04-sessions-memory.md) | done |
| 5 | [Refund process as a workflow graph](docs/step-05-workflow-graph.md) | done |
| 6 | [Human approval, pause and resume](docs/step-06-human-approval.md) | done |
| 7 | [Multi-agent patterns, reflection](docs/step-07-multi-agent.md) | in progress |
| 8 | RAG and MCP | |
| 9 | Security: injection, PII, callbacks, plugins | |
| 10 | Tracing, cost, model fallback, failure drills | |

## Setup (Cloud Shell, once)

```
git clone <your repo URL>
cd google-adk-poc
python3 --version        # needs 3.11 or newer
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Put your Gemini API key in `.env`.

## Each time

```
git pull
source .venv/bin/activate
pytest
```
# google-adk-poc
