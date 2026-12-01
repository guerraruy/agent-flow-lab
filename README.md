# AgentFlow Lab

AgentFlow Lab is a portfolio project for running and inspecting agentic AI workflows. The FastAPI service runs a read-only Customer Support simulation in LangGraph, using deterministic model responses and fictional PostgreSQL order data. Live Mode is disabled, and startup requires no OpenAI or Telegram credentials.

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
| FastAPI readiness | http://localhost:8000/health |
| PostgreSQL | 127.0.0.1:5432 |

Change the host ports in `.env` if needed. The scripts bind all three services to loopback. Compose applies the Alembic migrations before starting FastAPI. LangGraph initializes its own checkpoint tables at startup. The readiness endpoint runs a PostgreSQL query and returns HTTP 503 if the database cannot be reached.

The workspace opens with a fictional shipped order. Run it in Free Simulation, then switch between Workflow View, Live Architecture and Trace. Edit the request type to try a different path. The playback speed changes how the browser presents stored events. Execution timestamps, measured durations and cancellation come from the backend.

Frontend source and backend application code reload during development. Run the start script again after changing dependencies or build configuration. Use `docker compose logs -f` to see service output and `./scripts/stop-local.sh` to stop the stack. The database volume persists across stops. PostgreSQL uses `POSTGRES_PASSWORD` when first initializing that volume.

## Local checks

With Node.js 22.23.5 and uv 0.12.3 installed, run the same focused checks as CI. uv selects Python 3.14.10 from `backend/.python-version`.

```sh
(cd frontend && npm ci && npm run lint && npm run typecheck && npm test && npm run build)
(cd backend && uv sync --locked && uv run --locked ruff check . && uv run --locked ruff format --check . && uv run --locked pytest)
```

For host-side FastAPI or Alembic commands, copy `backend/.env.example` to `backend/.env`, match the database port and password from the root configuration, and pass `--env-file .env` to `uv run` from `backend/`.

The Simulation integration test uses real PostgreSQL and HTTP/SSE. Run `uv run --locked pytest` from `backend/` with `AGENTFLOW_TEST_DATABASE_URL` pointing to an isolated local database migrated using `alembic upgrade head`.

## Try the Simulation API

Send requests to the backend directly. OpenAPI reference is available at `http://127.0.0.1:8000/docs`.

1. Establish an anonymous cookie with `POST /session`, then use that cookie on run requests. `GET /workflows` provides preset inputs and schemas.
2. Send JSON to `POST /runs` with `workflow_id` set to `customer_support` and `input` set to `{"order_id":"ORD-1001","request_type":"order_status"}`. Optional `locale` accepts `en`, `it`, or `pt-BR`. Try `ORD-9999` for a missing order or `refund` as the request type for the unsupported route.
3. Use `GET /runs` for recent runs and `GET /runs/{id}` for authoritative status and results. `POST /runs/{id}/cancel` records a cancellation request and stops subsequent graph work at operation boundaries.
4. Open `GET /runs/{id}/events` for SSE. Reconnect with `Last-Event-ID` or `?after=<sequence>` to receive subsequent events. The header takes precedence. Event IDs are scoped to a run. Reaching the terminal event closes the stream. EventSource clients should also close their connection on a terminal event.

The engine uses one backend worker. Initial limits are four concurrent runs globally, one per session, ten starts per minute per session, forty per coarse network, and twenty seconds per run. It also bounds graph steps, model and tool calls, request size, and event volume. On startup, runs left active by the previous process become terminal. For browser calls, use credentialed requests and the same hostname for both local services. Set `FRONTEND_ORIGINS` to exact allowed origins outside Compose. The frontend uses the current hostname and port 8000 by default. For a host-run frontend, set `NEXT_PUBLIC_API_PORT` when using a custom API port or `NEXT_PUBLIC_API_URL` for a separate API origin. Cookies default to secure, with local HTTP configured explicitly.

See [SPEC.md](SPEC.md) for product requirements and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for milestone scope and status.
