# AgentFlow Lab

AgentFlow Lab is a portfolio project for running and inspecting agentic AI workflows. The FastAPI service runs four LangGraph simulations. Customer Support uses real MCP tools and fictional PostgreSQL data. Product Launch Analyzer runs parallel specialists over bundled fictional market data and deterministic forecasts. Quality Review revises a feature specification using structured evaluator feedback. Intelligent Project Planner delegates scope, resource and scheduling decisions to three specialists and validates feasibility in Python. Live Mode is disabled, and startup requires no OpenAI or Telegram credentials.

## Start locally

Install Docker with the Compose plugin (`docker compose`), then run from the repository root:

```sh
cp .env.example .env
# Set POSTGRES_PASSWORD in .env to a development-only value.
./scripts/start-local.sh
```

| Service | Default address |
|---|---|
| Home | http://localhost:3000 |
| Customer Support workspace | http://localhost:3000/workspace |
| Product Launch workspace | http://localhost:3000/workspace?scenario=product_launch |
| Quality Review workspace | http://localhost:3000/workspace?scenario=quality_review |
| Intelligent Project Planner workspace | http://localhost:3000/workspace?scenario=project_planner |
| FastAPI readiness | http://localhost:8000/health |
| PostgreSQL | 127.0.0.1:5432 |

Change the host ports in `.env` if needed. The scripts bind all three services to loopback. Compose applies the Alembic migrations before starting FastAPI. LangGraph initializes its own checkpoint tables at startup. The readiness endpoint runs a PostgreSQL query and returns HTTP 503 if the database cannot be reached.

Try delivery tracking, a damaged item refund, a duplicate payment, an order cancellation before dispatch, or a missing shipment in Free Simulation. In **Demo conditions**, set the damaged order's age to 31 days to see the fictional 30-day return policy refuse the refund. The unedited damaged item preset pauses for approval. Reload the page or restart the backend to reopen that run in the same browser session and approve or reject it.

One local MCP SDK subprocess exposes `get_order`, `get_shipment` and `get_payment_status` over stdio. It reads shared fictional fixtures from PostgreSQL; edits apply only to the current run. Python checks policy and calculates in integer euro cents. Only an approved proposal can create a fictional ledger entry, at most one per run.

In Product Launch Analyzer, choose a language-learning platform, team productivity app or small-business SaaS. Edit the monthly price, demand, initial investment or recurring costs. Pandas aggregates the quarterly forecasts and NumPy varies demand by ±20% around the chosen case. Under **Demonstrate recovery**, choose **Both attempts fail** to see a missing risk report alongside the preserved market and financial findings. All projections are fictional.

In Quality Review, choose password reset, order cancellation or notification preferences. Edit the feature goal, toggle an additional requirement or change the score threshold and iteration limit. The evaluator scores each draft against five rubric criteria and returns actionable issues to the generator. Inspect the scores and compare versions side by side. Set the threshold to 100 and the iteration limit to 1 to see a draft stop without acceptance.

In Intelligent Project Planner, choose an e-commerce launch, language-learning app or internal dashboard. Edit the objective, budget, working-day deadline and team size. Try the dashboard preset to see the supervisor revise tooling and scope in response to cost checks. Set a budget of €500, a three-day deadline and a one-person team to see an infeasible roadmap and its unresolved constraints. All rates and milestones are fictional.

Switch between Workflow View, Live Architecture and Trace to follow the same persisted observations. Playback speed changes how the browser presents the events. Execution timestamps, measured durations and approval state come from the backend.

Frontend source and backend application code reload during development. Run the start script again after changing dependencies or build configuration. Use `docker compose logs -f` to see service output and `./scripts/stop-local.sh` to stop the stack. The database volume persists across stops. PostgreSQL uses `POSTGRES_PASSWORD` when first initializing that volume.

## Local checks

With Node.js 22.23.5 and uv 0.12.3 installed, run the same focused checks as CI. uv selects Python 3.14.10 from `backend/.python-version`.

```sh
(cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build)
(cd backend && uv sync --locked && uv run --locked ruff check . && uv run --locked ruff format --check . && uv run --locked pytest)
```

For host-side FastAPI or Alembic commands, copy `backend/.env.example` to `backend/.env`, match the database port and password from the root configuration, and pass `--env-file .env` to `uv run` from `backend/`.

The integration tests use real PostgreSQL, HTTP/SSE and local MCP over stdio. Run `uv run --locked pytest` from `backend/` with `AGENTFLOW_TEST_DATABASE_URL` pointing to an isolated local database migrated using `alembic upgrade head`. Live tests use fixture grants and a mocked HTTP transport for the OpenAI SDK.

## Try the Simulation API

Send requests to the backend directly. OpenAPI reference is available at `http://127.0.0.1:8000/docs`.

1. Establish an anonymous cookie with `POST /session`, then use that cookie on run requests. `GET /workflows` provides preset inputs and schemas.
2. Send JSON to `POST /runs` with `workflow_id` set to `customer_support` and `input` set to `{"order_id":"ORD-1001","request_type":"order_status"}`. Optional `locale` accepts `en`, `it`, or `pt-BR`. Try `ORD-9999` for a missing order or `other` as the request type for the unsupported route.
3. Use `GET /runs` for recent runs and `GET /runs/{id}` for authoritative status and results. `POST /runs/{id}/cancel` records a cancellation request and stops subsequent graph work at operation boundaries.
4. When a run is `awaiting_approval`, send `{"action_id":"<pending_action.id>","decision":"approve"}` to `POST /runs/{id}/resume`. Use `reject` to decline. The session, run, action ID and decision are checked before LangGraph resumes its existing thread.
5. Open `GET /runs/{id}/events` for SSE. Reconnect with `Last-Event-ID` or `?after=<sequence>` to receive subsequent events. The header takes precedence. Event IDs are scoped to a run. Reaching the terminal event closes the stream. EventSource clients should also close their connection on a terminal event.

The engine uses one backend worker. Initial limits are four concurrent runs globally, one per session, ten starts per minute per session, forty per coarse network, and twenty seconds per Simulation run. It also bounds graph steps, model and tool calls, request size, and event volume. On startup, runs left active by the previous process become terminal. Runs awaiting approval retain their checkpoints and proposals until a decision or cancellation. For browser calls, use credentialed requests and the same hostname for both local services. Set `FRONTEND_ORIGINS` to exact allowed origins outside Compose. The frontend uses the current hostname and port 8000 by default. For a host-run frontend, set `NEXT_PUBLIC_API_PORT` when using a custom API port or `NEXT_PUBLIC_API_URL` for a separate API origin. Cookies default to secure, with local HTTP configured explicitly.

## Protected Live configuration

The shared graphs can use the OpenAI Responses adapter when the database switch is enabled and a valid session grant exists. The switch starts off. The server reads `OPENAI_API_KEY` and an optional `LIVE_POLICY_JSON` at startup. The `scenarios` object accepts overrides keyed by workflow ID for `model`, `reasoning`, `input_tokens`, `output_tokens`, `calls`, and `run_usd`. The `prices` object accepts per-model rates in USD per million tokens under `input`, `cached_input`, `cache_write`, and `output`. Every paid path requires a current `verified_through` UTC date set after operator verification. The default configuration leaves this date unset.

The initial model is `gpt-6-luna` with low reasoning effort. Standard short-context reference rates are $0.10 input, $0.01 cached input, $0.125 for a 30-minute cache write, and $0.50 output per million tokens. GPT-6 Sol is also allowlisted for explicit scenario configuration, with its own rates and budget requirements. The adapter reserves at the highest configured input rate and caps billable output including reasoning. Requests use a conservative local input size bound with framing headroom. The adapter checks provider-reported usage against those bounds and disables Live on an unexpected billing response. [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) · [OpenAI pricing](https://developers.openai.com/api/docs/pricing)

The PostgreSQL ledger uses UTC calendar months based on attempt authorization. Each Live run reserves its cap and consumes one grant execution at admission. Pauses release unused capacity and resume reacquires the remaining allowance. Attempts with unknown charges keep their full debit in the original month and against the grant. API costs shown in the workspace are estimates from reported usage and the configured price table.

See [SPEC.md](SPEC.md) for product requirements and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for milestone scope and status.

### Telegram access and owner controls

Visitors request Live access from the homepage or workspace. The backend stores the request for the current browser session and sends its details to the owner’s private Telegram chat. Requests await review for up to 48 hours. One delivery retry becomes available after a minute if Telegram did not confirm delivery. New requests are limited to one every 10 minutes per session, three per session per day, eight per coarse network per hour and 30 globally per hour. Only the requesting browser can use an approved grant.

For a future authorized deployment, set `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET` (32–256 characters from `A–Z a–z 0–9 _ -`), `TELEGRAM_OWNER_USER_ID` and `TELEGRAM_OWNER_CHAT_ID` in the FastAPI environment. Start a private chat with the bot using the owner account. Register `https://<api-host>/webhooks/telegram` with the same secret using `setWebhook`, with `allowed_updates: ["message", "callback_query"]` and `max_connections: 1`. The app validates both the owner user and private chat IDs. Keep all bot settings in the backend environment. See the [Telegram Bot API webhook documentation](https://core.telegram.org/bots/api#setwebhook).

The owner can approve or reject from the request message. `/status` shows the switch and system summary, `/usage` shows UTC monthly accounting, `/requests` lists recent pending requests, and `/access` lists grants and their remaining allowances. Copy a grant’s `/revoke <id>` command from the approval message or `/access` to revoke it. `/disable` stops new paid attempts immediately after the switch is saved. `/enable` requires configured OpenAI access, verified pricing and valid budget limits, and takes effect only for eligible sessions. The default database switch is off. Approval does not turn it on. Grant defaults in `app_settings` are 24 hours, five runs and USD 0.25, with a USD 5.00 global monthly cap. Telegram keeps its own copies of messages under its retention controls.
