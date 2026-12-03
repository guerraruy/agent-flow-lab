# AgentFlow Lab

AgentFlow Lab is an interactive engineering portfolio. Open a ready-to-run example, adjust its inputs, and follow the decisions, tools and persisted state behind the result. The interface supports English, Italian and Brazilian Portuguese, with Dark, Light and System themes.

[Open AgentFlow Lab](https://agentflow.ruyguerra.dev) · [Browse the source on GitHub](https://github.com/guerraruy/agent-flow-lab)

| Workflow | Agentic pattern | Try it |
| --- | --- | --- |
| Customer Support | Model-selected tools, conditional routing and persistent human approval | Start with **Damaged item refund**. Approve or reject the fictional proposal, or change the order age to 31 days to see the eligibility path. |
| Product Launch Analyzer | Parallel specialists, deterministic analytics and state reduction | Change pricing or demand. Select **Both attempts fail** under recovery to see how the workflow handles missing risk analysis. |
| Quality Review Agent | Evaluator–optimizer with structured feedback and bounded revision | Set the quality threshold to 100 and allow one iteration to inspect a run that stops without acceptance. |
| Intelligent Project Planner | State-dependent supervisor delegation and deterministic feasibility checks | Try **Internal dashboard** for iterative delegation. Tighten the budget or deadline to see which constraints become infeasible. |

## Run and inspect

**Free Simulation** runs real LangGraph graphs, Python tools, MCP and PostgreSQL persistence with deterministic, input-dependent model responses. It requires no account, provider key or Telegram configuration. **Live Mode** uses the same graphs with the OpenAI Responses API adapter. Approved access is complimentary and limited by execution count and expiration. Live is disabled by default.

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

The public Simulation workspace is at [agentflow.ruyguerra.dev](https://agentflow.ruyguerra.dev). Vercel serves Next.js, and browsers connect directly to the Render API at `api.agentflow.ruyguerra.dev` for REST and SSE. The API exposes a [public health endpoint](https://api.agentflow.ruyguerra.dev/health). A separate Neon PostgreSQL 18 database stores sessions, demo data, events and native LangGraph checkpoints. The FastAPI container hosts the local MCP subprocess. Live Mode is disabled at public release and requires operator enablement and a session grant.

| Setting | Location and use |
| --- | --- |
| `NEXT_PUBLIC_API_URL` | Vercel Production build environment. Set to `https://api.agentflow.ruyguerra.dev` and rebuild after any change. |
| `DATABASE_URL` | Render secret. Use the direct TLS PostgreSQL connection for the dedicated AgentFlow database. |
| `FRONTEND_ORIGINS`, `COOKIE_SECURE` | Render Blueprint sets `https://agentflow.ruyguerra.dev` and `true`. This enables exact-origin credentialed CORS and the host-only `Secure`, `HttpOnly`, `SameSite=Lax` API session cookie. Browser mutations also check the request origin. |
| `OPENAI_API_KEY`, `LIVE_POLICY_JSON` | Render-only settings for approved Live operation. Leave both unset for a Simulation-only deployment. New databases initialize the global Live switch to off. |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `TELEGRAM_OWNER_USER_ID`, `TELEGRAM_OWNER_CHAT_ID` | Optional backend settings for the private owner bot. Configure a webhook separately under `/webhooks/telegram`. |

### Deploy from GitHub

1. Check the existing provider dashboards for available capacity. On Vercel, check the personal Hobby team's project and usage allowances. On Render, check the Hobby workspace's remaining Free instance hours, bandwidth, build minutes, custom-domain slots and billing settings. Render can charge for bandwidth overages when a payment method is linked. Confirm a zero-cost path before provisioning and leave other projects and their billing settings alone. On Neon, check project and storage capacity. [Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Render pricing](https://render.com/pricing) · [Render bandwidth](https://render.com/docs/outbound-bandwidth) · [Neon pricing](https://neon.com/pricing)
2. Create a dedicated Neon Free project in AWS Frankfurt with an empty database. In **Connect**, turn off connection pooling and obtain the direct PostgreSQL connection string with TLS enabled. Alembic seeds the fictional retailer rows, and Product Launch reads its bundled fictional dataset.
3. Give the Render and Vercel GitHub integrations access to `guerraruy/agent-flow-lab` in the owner's GitHub account. On Render, create a **Blueprint** from `main` and the root `render.yaml`. Confirm the preview shows one new `agentflow-lab-api` Docker web service in Frankfurt on Free compute. Enter the connection string directly in Render's `DATABASE_URL` secret field. The same setting accepts a compatible PostgreSQL URL from another provider. Leave the OpenAI and Telegram settings unset for the initial Simulation deployment. Auto-deploy is off for the backend. Run manual deploys when the service is quiet, since a restart can interrupt an active execution. [Render Git integration](https://render.com/docs/git-provider)
4. On Vercel, import the repository into the owner's Hobby team. Use production branch `main`, Root Directory `frontend`, Next.js and Node.js `22.x`. Add `NEXT_PUBLIC_API_URL` to Production before the build. Use a commit associated with the owner's linked GitHub identity. [Vercel Git deployments](https://vercel.com/docs/git) · [Vercel monorepos](https://vercel.com/docs/monorepos)

The Docker startup command runs `alembic upgrade head` and starts one Uvicorn worker on Render's `PORT`. FastAPI initializes the native checkpoint tables and one local MCP subprocess before accepting traffic. The database pool has one minimum and eight maximum connections, with separate short-lived MCP connections. Render uses its default TCP health probe. Check Render's deploy logs for startup, query `SELECT version_num FROM alembic_version;` in the Neon SQL Editor to confirm migration `0006`, and call `/health` on demand to check PostgreSQL and confirm `live_enabled: false`. [Render health checks](https://render.com/docs/health-checks)

### DNS and HTTPS

Add only `agentflow.ruyguerra.dev` in Vercel's project Domains settings and `api.agentflow.ruyguerra.dev` in Render's service Custom Domains settings. In the existing Cloudflare `ruyguerra.dev` zone, add these records with **DNS only** proxy status and **Auto** TTL. The providers supply the exact targets after the project and service have been created.

| Type | Cloudflare name | Target |
| --- | --- | --- |
| CNAME | `agentflow` | The project-specific CNAME value shown by Vercel for `agentflow.ruyguerra.dev`. |
| CNAME | `api.agentflow` | The service's assigned `onrender.com` hostname shown by Render. |

If Vercel requests ownership verification, add its exact TXT value at the specified name while preserving existing TXT values. Keep the existing nameservers and other application records intact. Complete verification in both dashboards and wait for managed certificates. Smoke-test the canonical HTTPS pair so the browser uses the intended same-site session cookie. [Vercel custom domains](https://vercel.com/docs/domains/working-with-domains/add-a-domain) · [Render custom domains](https://render.com/docs/custom-domains) · [Render with Cloudflare](https://render.com/docs/configure-cloudflare-dns)

### Telegram owner setup

1. In Telegram, use `@BotFather` and `/newbot` to create a dedicated bot. Save its token privately. Open the bot in a private chat, tap **Start**, and send a setup message.
2. Before registering a webhook, call `getUpdates` using the Bot API. From your setup message, use the numeric `message.from.id` for `TELEGRAM_OWNER_USER_ID` and `message.chat.id` for `TELEGRAM_OWNER_CHAT_ID`. Confirm `message.chat.type` is `private`. Use the local command below to print just the two IDs.
3. Generate a webhook secret in a private terminal with `openssl rand -hex 32`. Enter the token, secret and both IDs directly in the Render service's Environment tab. Redeploy and confirm the canonical API is healthy. Keep the OpenAI settings unset and Live off.
4. Run the same command below with `webhook` in place of `ids` to register the canonical HTTPS webhook. It prompts privately for the token and the same webhook secret. A successful response confirms registration. With separate owner authorization for a notification test, submit a clearly fictional request in the deployed UI, decide it in Telegram and confirm the requesting browser sees the decision with Live still locked. [BotFather setup](https://core.telegram.org/bots/tutorial#obtain-your-bot-token) · [Telegram Bot API](https://core.telegram.org/bots/api#setwebhook)

```sh
python3 - ids <<'PY'
import json
import sys
from getpass import getpass
from urllib.error import URLError
from urllib.request import Request, urlopen

mode = sys.argv[1]
if mode not in {"ids", "webhook"}:
    sys.exit("Choose ids or webhook.")
token = getpass("Bot token: ").strip()
updates = ["message", "callback_query"]
method, payload = "getUpdates", {"allowed_updates": updates}
if mode == "webhook":
    method = "setWebhook"
    payload = {
        "url": "https://api.agentflow.ruyguerra.dev/webhooks/telegram",
        "secret_token": getpass("Webhook secret: ").strip(),
        "max_connections": 1,
        "allowed_updates": updates,
    }
request = Request(
    f"https://api.telegram.org/bot{token}/{method}",
    data=json.dumps(payload).encode(),
    headers={"Content-Type": "application/json"},
)
try:
    with urlopen(request, timeout=15) as response:
        result = json.load(response)
except (URLError, TimeoutError, ValueError):
    sys.exit(f"Telegram {method} failed. Check bot setup and connectivity.")
if not result.get("ok"):
    sys.exit(f"Telegram {method} was rejected.")
if mode == "webhook":
    print("Webhook registered.")
else:
    pairs = set()
    for update in result["result"]:
        message = update.get("message", {})
        chat = message.get("chat", {})
        sender = message.get("from", {})
        if chat.get("type") == "private" and "id" in sender:
            pairs.add((sender["id"], chat["id"]))
    for user_id, chat_id in sorted(pairs):
        print(f"Owner user ID {user_id}, private chat ID {chat_id}")
    if not pairs:
        sys.exit("Send a message to the bot from your private chat and retry.")
PY
```

### Restricted access and cost protection

Visitors can submit a name, company and optional LinkedIn profile for the owner to review in Telegram. Free Simulation remains available while a request is pending. Approval creates a grant for the requesting browser. The notification flow supports one bounded retry if delivery is unconfirmed. The owner uses inline approve/reject buttons or the bot commands `/status`, `/usage`, `/requests`, `/access`, `/revoke <id>`, `/disable` and `/enable`. Approval alone leaves the global Live switch in its current state.

Defaults are 24 hours, five executions and USD 0.25 per grant, with a USD 5 global cap per UTC calendar month. The Budget Guard atomically reserves run cost and consumes one execution at admission, then rechecks authorization, pricing and reservation for every attempt. A paused run releases unused capacity and reacquires the remaining allowance on resume. Unknown charges remain conservatively accounted for. The visitor interface shows technical metrics, remaining executions and access expiration. The private Telegram owner controls retain financial details.

To restore the operational cap after a validation window, use the SQL Editor for the production Neon database used by Render. While Live is disabled, update the cap:

```sql
UPDATE app_settings
SET monthly_budget_usd = 5.00
WHERE singleton AND NOT live_enabled
RETURNING monthly_budget_usd, live_enabled;
```

Confirm that the returned row shows USD 5.00 and `false`. Use the owner bot’s `/usage` command to confirm the new cap and the recorded spend for the current UTC month. The update changes only the cap. The usage ledger, reservations and grants retain their existing records.

For authorized Live operation, enter a dedicated OpenAI project key directly in the Render service's Environment settings. The adapter defaults to `gpt-6-luna` with low reasoning effort. Set `prices.gpt-6-luna.verified_through` in `LIVE_POLICY_JSON` to the last UTC date the configured prices are approved for use. The guard requires a current verification date before allowing a provider attempt. As checked on 2026-12-03, the Standard short-context rates per million tokens were USD 0.10 uncached input, USD 0.01 cached input, USD 0.125 for 30-minute cache writes and USD 0.50 output. Output already includes billable reasoning tokens. [OpenAI model](https://developers.openai.com/api/docs/models/gpt-6-luna) · [OpenAI pricing](https://developers.openai.com/api/docs/pricing) · [Render environment settings](https://render.com/docs/configure-environment-variables)

### Hosted Live validation

The December 3, 2026 validation used OpenAI `gpt-6-luna` with low reasoning on the deployed Render service. Dedicated sessions were approved through Telegram, and a separate anonymous session was refused Live admission. Usage and cost were checked against persisted execution events. After validation, both session grants were revoked and hosted Live Mode was confirmed disabled. The owner restored the operational monthly cap to USD 5.00, and the validation charges remained recorded.

| Workflow | Provider calls | Input / output tokens | Estimated API cost (USD) | Observed outcome |
| --- | ---: | ---: | ---: | --- |
| Customer Support | 3 | 837 / 84 | 0.0001257 | The corrected refund run selected shipment and payment tools, completed three MCP reads, and resumed from a persisted approval to record one fictional EUR 89.90 refund. |
| Product Launch | 4 | 1,260 / 618 | 0.0004350 | Parallel specialists produced structured findings and a recommendation. Financial facts and sensitivity matched deterministic calculations. |
| Quality Review | 4 | 2,815 / 1,882 | 0.0012225 | One feedback-driven revision. Scores 85 and 86. Stopped at the two-iteration limit without meeting the threshold of 100. |
| Project Planner | 7 | 3,266 / 870 | 0.0007616 | The supervisor delegated to resource, technical and schedule specialists, then returned a feasible plan. Deterministic feasibility checks reproduced the result. |

Two earlier Support attempts took the unsupported route before the classifier prompt was clarified. They consumed four calls and 1,033 tokens at an estimated USD 0.0002469. Including those attempts, total estimated API cost was USD 0.0027917 across 22 calls and 12,665 provider-reported tokens. The 3,813 output tokens include 1,965 reasoning tokens. No cache reads, cache writes or uncertain charges were recorded. Browser access was unavailable for direct inspection of the Live workspace.

### Retention and operating limits

Terminal runs, events, checkpoints and fictional actions become eligible for removal after seven days. The same window applies to access request details after submission. Cleanup protects active and resumable executions, financial commitments, grants and accounting. It runs in bounded batches at backend startup and on visitor-session initialization at most hourly. Messages sent to Telegram are subject to Telegram’s own retention controls.

The backend allows four concurrent executions globally, one active execution per session and a 20-second Simulation timeout. Model/tool calls, graph steps and event volumes are bounded. The engine marks jobs left active by a restart interrupted. Persisted approval pauses remain recoverable for the owning session. Demo data and projections are fictional, and Simulation is tuned to supported examples.

The deployed tiers have a USD 0 monthly base price. Published limits were checked on 2026-12-01. Hosted Simulation verified all four workflows, SSE reconnect and same-session approval and resume. Render CPU and memory metrics were unavailable in the Free workspace. Local resource-constrained production validation observed 174 MiB of memory use under a 512 MiB limit.

In the hosted startup checks, the browser recovered automatically from a session `503`. A separate cold-start check confirmed Render spin-down through its documented `/robots.txt` response before opening the canonical workspace in a fresh browser context. The startup message appeared within one second and **Run workflow** became available after 53 seconds without manual retry. The API health check then reported `database: ok` and `live_enabled: false`. [Render spin-down detection](https://render.com/docs/free#automatic-robotstxt-responses)

- **Vercel Hobby** covers personal portfolio use and includes up to 200 projects, 50 custom domains per project and 100 GB of Fast Data Transfer. [Vercel plans](https://vercel.com/docs/plans) · [Vercel limits](https://vercel.com/docs/limits)
- **Render Free on Hobby** has 0.1 CPU, 512 MB RAM and an ephemeral filesystem. The workspace shares 750 Free instance hours, 5 GB of outbound bandwidth and 500 Starter pipeline minutes per month, plus two included custom domains. Render lists additional domains at USD 0.25/month each. Free web services sleep after 15 minutes without inbound traffic. Render estimates roughly a minute to start again. The workspace explains the delay and retries transient startup failures for up to 90 seconds before offering a manual retry. [Render Free](https://render.com/docs/free) · [Render compute](https://render.com/docs/compute-plans) · [Render pricing](https://render.com/pricing)
- **Neon Free** includes 100 projects, 100 compute-unit hours and 5 GB of public transfer per project per month, and 1 GB of storage per project with a 20 GB aggregate cap. Compute sleeps after five minutes idle. Active queries such as SSE event reads use compute. Exceeding compute or transfer quotas can suspend database access until the next billing period. [Neon pricing](https://neon.com/pricing)

See [SPEC.md](SPEC.md) for product requirements and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for task status.
