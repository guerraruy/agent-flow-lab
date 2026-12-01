# AgentFlow Lab

AgentFlow Lab is an interactive engineering portfolio. Open a ready-to-run example, adjust its inputs, and follow the decisions, tools and persisted state behind the result. The interface supports English, Italian and Brazilian Portuguese, with Dark, Light and System themes.

| Workflow | Agentic pattern | Try it |
| --- | --- | --- |
| Customer Support | Model-selected tools, conditional routing and persistent human approval | Start with **Damaged item refund**. Approve or reject the fictional proposal, or change the order age to 31 days to see the eligibility path. |
| Product Launch Analyzer | Parallel specialists, deterministic analytics and state reduction | Change pricing or demand. Select **Both attempts fail** under recovery to see how the workflow handles missing risk analysis. |
| Quality Review Agent | Evaluator–optimizer with structured feedback and bounded revision | Set the quality threshold to 100 and allow one iteration to inspect a run that stops without acceptance. |
| Intelligent Project Planner | State-dependent supervisor delegation and deterministic feasibility checks | Try **Internal dashboard** for iterative delegation. Tighten the budget or deadline to see which constraints become infeasible. |

## Run and inspect

**Free Simulation** runs real LangGraph graphs, Python tools, MCP and PostgreSQL persistence with deterministic, input-dependent model responses. It requires no account, provider key or Telegram configuration. **Live Mode** uses the same graphs with the OpenAI Responses API adapter, subject to owner approval and server-side financial checks. Live is disabled by default.

**Workflow View** highlights observed graph transitions, concurrent specialists, revision loops and approval pauses. **Live Architecture View** follows the components that participated in the selected execution. **Trace**, **Execution Inspector** and the timeline use the same persisted Server-Sent Events. Playback speed changes presentation. The backend’s timestamps, durations and approval state remain authoritative. Recent runs can be reopened in the same browser session. Each run captures its output language when it starts.

## Architecture

Next.js, React, TypeScript and React Flow render the workspace. A single FastAPI worker manages REST commands and SSE. LangGraph runs the typed graphs. PostgreSQL, Psycopg and Alembic handle sessions, execution events and financial persistence. Pandas aggregates fictional product data and NumPy calculates demand sensitivity.

Customer Support uses one local MCP SDK subprocess over stdio. Its read tools query fictional orders, shipments and payments. Python enforces policy and computes amounts in integer euro cents. A LangGraph checkpoint preserves an immutable approval proposal across reloads or backend restarts. Approving can record one idempotent fictional action. The project performs no real commerce operations.

## Local setup

Install Docker with Compose. From the repository root:

```sh
cp .env.example .env
# Set POSTGRES_PASSWORD to a local development password.
./scripts/start-local.sh
```

Open [the homepage](http://localhost:3000). The API readiness endpoint is at [localhost:8000/health](http://localhost:8000/health), with the REST reference at [localhost:8000/docs](http://localhost:8000/docs). PostgreSQL listens on loopback port 5432. Change host ports in `.env` if needed. Compose runs Alembic before FastAPI starts. LangGraph initializes its own checkpoint tables.

Use `docker compose logs -f` for service output and `./scripts/stop-local.sh` to stop. The PostgreSQL volume persists across stops. Its password is set at initial creation. For host-side development, use the Node 22 version declared in `frontend/package.json` and uv with the Python version in `backend/.python-version`. Copy `backend/.env.example` to `backend/.env` and match the database port and credentials before passing `--env-file .env` to `uv run` from `backend/`.

```sh
(cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build)
(cd backend && uv sync --locked && uv run --locked ruff check . && uv run --locked ruff format --check .)
```

Run selected backend tests with `uv run --locked pytest` from `backend/`. Set `AGENTFLOW_TEST_DATABASE_URL` to an isolated local database migrated using `alembic upgrade head`. Integration tests use PostgreSQL and local MCP, with test doubles for OpenAI and Telegram.

## Deployment configuration

| Setting | Location and use |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Frontend build environment. Set the API HTTPS origin in a hosted setup. Compose supplies the local port via `NEXT_PUBLIC_API_PORT`. |
| `DATABASE_URL` | Backend PostgreSQL connection. Run `alembic upgrade head` before starting one Uvicorn worker. |
| `FRONTEND_ORIGINS`, `COOKIE_SECURE` | Backend. Allow exact HTTPS frontend origins and keep secure cookies enabled. Host the frontend and API on the same site so the host-only API cookie works with credentialed REST and SSE. |
| `OPENAI_API_KEY`, `LIVE_POLICY_JSON` | Optional backend Live configuration. Leave unset for Simulation. The policy supports scenario model/token/run limits and a price table, with a current `verified_through` UTC date required for paid attempts. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_OWNER_USER_ID`, `TELEGRAM_OWNER_CHAT_ID` | Optional backend settings for the private owner bot. Configure a webhook separately under `/webhooks/telegram`. |

For an authorized Telegram setup, register the HTTPS webhook with the configured secret, `max_connections: 1` and `allowed_updates: ["message", "callback_query"]`. The app checks the webhook secret and both owner IDs. [Telegram Bot API webhook reference](https://core.telegram.org/bots/api#setwebhook)

### Restricted access and cost protection

Visitors can submit a name, company and optional LinkedIn profile for the owner to review in Telegram. Free Simulation remains available while a request is pending. Approval creates a grant for the requesting browser. The notification flow supports one bounded retry if delivery is unconfirmed. The owner uses inline approve/reject buttons or the bot commands `/status`, `/usage`, `/requests`, `/access`, `/revoke <id>`, `/disable` and `/enable`. Approval alone leaves the global Live switch in its current state.

Defaults are 24 hours, five executions and USD 0.25 per grant, with a USD 5 global cap per UTC calendar month. The Budget Guard atomically reserves run cost and consumes one execution at admission, then rechecks authorization, pricing and reservation for every attempt. A paused run releases unused capacity and reacquires the remaining allowance on resume. Unknown charges remain conservatively accounted for. The UI shows estimated API cost and separately held uncertain charges.

### Retention and operating limits

Terminal runs, events, checkpoints and fictional actions become eligible for removal after seven days. The same window applies to access request details after submission. Cleanup protects active and resumable executions, financial commitments, grants and accounting. It runs in bounded batches at backend startup and on visitor-session initialization at most hourly. Messages sent to Telegram are subject to Telegram’s own retention controls.

The local baseline allows four concurrent executions globally, one active execution per session and a 20-second Simulation timeout. Model/tool calls, graph steps and event volumes are bounded. The engine marks jobs left active by a restart interrupted. Persisted approval pauses remain recoverable for the owning session. Demo data and projections are fictional, and Simulation is tuned to supported examples. Hosted operation and real OpenAI and Telegram integrations have yet to be validated.

See [SPEC.md](SPEC.md) for product requirements and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for task status.
