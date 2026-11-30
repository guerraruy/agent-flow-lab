# AgentFlow Lab

AgentFlow Lab is a portfolio project for running and inspecting agentic AI workflows. This bootstrap provides the localized Next.js shell, FastAPI service, and PostgreSQL development database. The workflow engine comes in later milestones. Live Mode is disabled, and startup requires no OpenAI or Telegram credentials.

## Start locally

Install Docker with the Compose plugin (`docker compose`), then run from the repository root:

```sh
cp .env.example .env
# Set POSTGRES_PASSWORD in .env to a development-only value.
./scripts/start-local.sh
```

| Service | Default address |
|---|---|
| Frontend | http://127.0.0.1:3000 |
| FastAPI readiness | http://127.0.0.1:8000/health |
| PostgreSQL | 127.0.0.1:5432 |

Change the host ports in `.env` if needed. The scripts bind all three services to loopback. Compose applies the Alembic migrations before starting FastAPI. The first migration establishes a baseline for future application tables. The readiness endpoint runs a PostgreSQL query and returns HTTP 503 if the database cannot be reached.

Frontend source and backend application code reload during development. Run the start script again after changing dependencies or build configuration. Use `docker compose logs -f` to see service output and `./scripts/stop-local.sh` to stop the stack. The database volume persists across stops. PostgreSQL uses `POSTGRES_PASSWORD` when first initializing that volume.

## Local checks

With Node.js 22.23.5 and uv 0.12.3 installed, run the same focused checks as CI. uv selects Python 3.14.10 from `backend/.python-version`.

```sh
(cd frontend && npm ci && npm run lint && npm run typecheck && npm run build)
(cd backend && uv sync --locked && uv run --locked ruff check . && uv run --locked ruff format --check . && uv run --locked pytest)
```

For host-side FastAPI or Alembic commands, copy `backend/.env.example` to `backend/.env`, match the database port and password from the root configuration, and pass `--env-file .env` to `uv run` from `backend/`.

See [SPEC.md](SPEC.md) for product requirements and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for milestone scope and status.
