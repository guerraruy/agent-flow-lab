# AgentFlow Lab — Functional and Technical Specification

**Version:** 1.0 — planning baseline  
**Status:** Approved specification (planning stages 1–5 approved)  
**Public URL:** `https://agentflow.ruyguerra.dev`  
**Documentation and source code language:** English

## 1. Purpose and scope

AgentFlow Lab is an interactive engineering laboratory for exploring agentic AI patterns. Visitors execute, modify and inspect workflows, observe the software architecture participating in their execution, and understand the distinction between deterministic software and language-model decisions.

The project complements TenderPulse AI rather than duplicating its RAG and document-processing capabilities. It demonstrates Python, FastAPI, LangGraph, tool calling, conditional routing, parallel execution, evaluation loops, dynamic delegation, persistent human approval, MCP and execution observability. Pandas and NumPy are used for meaningful deterministic analysis.

The audience includes nontechnical recruiters and technical interviewers. Visitors must be able to start a demonstration immediately, change inputs and observe consequences. Engineers must be able to inspect actual execution evidence and navigate to public source code. The visual experience must also demonstrate professional frontend engineering.

**Guiding principle: technical depth where it demonstrates a skill, simplicity everywhere else.** This is a portfolio application, not a commercial workflow platform. Do not introduce technologies, artificial agents, abstractions or validation processes solely to increase apparent sophistication.

### 1.1 Release scope

| Capability | Scope |
|---|---|
| Four interactive workflows | Required for portfolio release |
| Shared execution engine, real tools and persistent state | Required |
| Public Simulation Mode; restricted Live Mode | Required |
| Animated Workflow View and Live Architecture View | Required |
| Execution Inspector, trace and recent run history | Required |
| EN, IT, PT-BR; light/dark themes; responsive layout | Required |
| Telegram access approval and basic operational administration | Required |
| MCP integration in Customer Support | Included in baseline |
| Contextual GitHub links and visual speed controls | Included; keep small |
| Replay of recorded real AI runs | Optional, near the end |
| Guided Demo with extra contextual explanations | Optional |
| Downloadable JSON trace, run comparison | Optional |

An internal MVP may contain Customer Support and Product Launch only. The portfolio release contains all four workflows. Optional features must not block release.

### 1.2 Exclusions

No user registration, billing, organizations, multi-tenancy, generic workflow editor, arbitrary agent creation, arbitrary MCP endpoints, external commercial transactions, RAG/vector search, multi-provider routing, microservices, Kubernetes, Redis, Celery, Kafka, mandatory LangSmith or full infrastructure monitoring. No web administration dashboard, email approval, Pushover or custom mobile app. No exhaustive testing, formal audit, arbitrary coverage target or large-scale load certification.

## 2. Visitor experience

### 2.1 Navigation

- **Home:** plain-language purpose, four scenario cards with functional and technical descriptions, and prominent start action. Hero and card animations are illustrative, not actual execution traces.
- **Workflow Workspace:** shared configuration, execution, inspection and results interface.
- **Architecture:** overview of actual technologies and roles, distinct from the per-run Live Architecture View.
- **About:** project, author and professional links.
- **Privacy:** explanation of anonymous sessions, temporary data and Telegram access requests.

No mandatory tutorial, account, API key entry or technical configuration. Each experiment opens with a ready-to-run example. A visitor can modify relevant parameters and start another execution. Aim for first interaction in approximately 30 seconds; this is a UX goal, not a formal timing certification.

### 2.2 Visual identity and accessibility

Distinctive engineering-lab aesthetic rather than a generic admin dashboard. Initial direction: violet for AI agents, blue/cyan for data flow, teal for tools, dark navy surfaces and a carefully designed light counterpart. Geist and JetBrains Mono are proposed typography choices. Lucide icons, clear hierarchy, restrained gradients and purposeful glow effects.

Desktop: configuration on the left, graph or trace in the center, inspector on the right, timeline/metrics/result access below. Side panels can collapse. Mobile: single-column layout, tabs and on-demand panels instead of shrinking the desktop layout. Results and approval controls remain accessible.

Graphs support selection, pan, zoom and fit-to-view. Distinguish pending, running, completed, failed, skipped and waiting states using labels/icons as well as color. Animate active nodes, observed transitions, parallel branches, tool requests/responses, checkpoints, retries and final results. Respect reduced-motion preferences, keyboard access, focus visibility and adequate contrast. Never make an animation necessary for understanding a result.

### 2.3 Languages and themes

English (`en`), Italian (`it`) and Brazilian Portuguese (`pt-BR`) are required. English is default. Translate public pages, controls, scenarios, presets, validation/error messages, explanatory text and human-facing results. Format dates, numbers and currencies appropriately. Technical identifiers, events, tool names, raw JSON and source code remain in English. A run captures its requested output locale; changing interface language does not regenerate previous AI outputs or incur API charges. Simulated responses use localized templates or structured data; Live prompts request output in the selected language. No paid translation service.

The header language selector uses lightweight SVG flags of the United Kingdom (English), Italy (Italian) and Brazil (Brazilian Portuguese). When the header has room, all three appear in a horizontal row with single-click switching, a subtle border and background on the active choice, and native-language labels and tooltips. On compact headers, show the selected flag with a dropdown indicator. The dropdown lists all three flags with native language names and marks the active choice. Keep flag sizes consistent and inactive flags recognizable. Support keyboard navigation and accessible selection states in both themes.

Offer Light, Dark and System theme options. Default first-time visitors to Dark regardless of their operating system preference. System follows the operating system preference when selected. Persist the visitor’s explicit theme choice and language locally without an account. Apply the saved or default theme before the first paint. Use consistent themes across graphs, charts and inspection panels.

### 2.4 Workspace

Visitor selects a preset, optionally edits bounded parameters and runs it. The selected mode remains prominent. Views are synchronized without restarting a run:

| View | Purpose |
|---|---|
| Workflow | Nodes, agents, tools, conditional paths, parallel branches and loops |
| Architecture | Actual software components and observed interactions for this run |
| Trace | Chronological technical events, statuses and timing |
| Inspector | Details of selected node, invocation or architecture component |
| Result | Scenario-specific outcome and useful metrics |

The inspector presents available inputs/outputs, state changes, tool arguments/results, model metadata, routing decisions, validation, errors, real duration and usage. Distinguish repeated node invocations. A localized “Why this matters” explains the engineering concept. Link to relevant public GitHub source files; use real paths. Never expose private model reasoning, credentials, personal access-request details or other visitors’ data.

Recent executions are discoverable in the workspace; visitors can reopen their own runs and recover pending approvals from the same anonymous browser session. Clearly indicate backend startup, unavailability, reconnection, limit reached, cancellation and errors. A failed Simulation run must never silently switch to Live Mode.

## 3. Execution modes and authenticity

| Property | Simulation (default) | Live | Replay (optional) |
|---|---|---|---|
| Real LangGraph execution | Yes | Yes | No |
| Real tools and persistence | Yes | Yes | No new execution |
| Model decisions | Deterministic simulated responses | Actual LLM responses | Previously recorded |
| Editable bounded inputs | Yes | Yes | No |
| Interactive approval | Yes | Yes | No new approval |
| AI API consumption | None | Budgeted | None |
| Access | Public | Complimentary with session approval | Public |

Simulation and Live execute the same scenario graph, tool contracts, validation and state transitions. Only the model implementation differs. A simulation adapter uses current inputs and state to produce structured decisions and tool calls; it must not return a prerecorded run or fixed event sequence. It is not expected to understand unrestricted natural language. Provide controlled examples and inputs that support meaningful behavior changes. Live may accept bounded free text where appropriate. Never describe Simulation as actual AI inference.

Frontend consumes actual events, not a fabricated sequence. Backend time is separate from visual presentation time. Fast operations can be displayed at a readable pace through a small client-side event queue; offer slower, normal, faster and immediate presentation options. Concurrent tasks remain visibly concurrent, and real timestamps/durations do not change. Approval and cancellation reflect authoritative server state even when playback is behind. No artificial backend sleeps for visual effect.

If Replay is added, use sanitized recordings of actual Live runs and clearly identify them as recorded, with original model/usage metadata. It may operate independently of the backend. Do not fabricate a recording.

## 4. Workflow catalogue

All scenarios provide approximately three to five curated presets, bounded editable inputs, typed model decisions and outputs, deterministic validation, execution events and a dedicated result component. Register scenario metadata, input/output schemas, graph definition, model needs, tool permissions and visual node/edge metadata with the shared engine. Do not build a generic configuration language or graph editor. The diagrams below describe intended behavior, not mandatory exact node layouts.

### 4.1 Customer Support Agent — tool calling, routing and human approval

**Purpose:** handle requests for a fictional online retailer; demonstrate conditional routing, model-selected tools, deterministic policy enforcement, actual MCP calls, persistence and human-in-the-loop (HITL).

**Inputs:** order and request type (delivery status, damaged item/refund, duplicate payment, cancellation or missing shipment). Editable demo conditions can include order age, payment/shipment state and damage reason within validated fixtures. Treat edited conditions as per-run fictional data, not verified claims about actual orders. Live may interpret a bounded customer request; missing identifiers or unsupported requests produce a clarification or safe termination rather than invented data.

**Tools:** `get_order`, `get_shipment`, `get_payment_status` are read-only tools exposed by a real local MCP server. Direct Python functions implement policy checks, refund calculation and simulated refund/cancellation actions. Deterministic rules enforce eligibility and calculate amounts using exact currency arithmetic. A 30-day return window is a proposed fictional policy, not a claim about consumer law. Shared fixtures are immutable; isolate visitor-specific changes and simulated transactions by run/session. No real payment, shipment, refund or order is modified.

```mermaid
flowchart TD
  A[Customer request] --> B[Classify and select action]
  B --> C[Support agent]
  C --> D[Read-only MCP or Python tools]
  D --> C
  C --> E[Deterministic policy validation]
  E -->|Read-only or ineligible| F[Final response]
  E -->|Eligible write action| G[Persist and request human approval]
  G -->|Reject| F
  G -->|Approve| H[Revalidate and record simulated action]
  H --> F
```

The agent chooses applicable read tools and may invoke several within limits. Unsupported intent, missing records and ineligible requests terminate safely. Do not force every request through an approval gate. An approval payload specifies action, target and amount; bind it to the run and do not allow the approval request to change it. The visitor approves/rejects the fictional transaction in the workspace, independently of the owner's Telegram approval for paid access. Use a persisted LangGraph interrupt. Execute writes only after server validation and approval, with idempotency against duplicate writes on resume or retry.

**Result:** customer-friendly response, order/payment facts, policy outcome, human decision and simulated transaction status. Show explicitly that no real money moves.

**Demonstration:** change an eligible damaged order to exceed the return period and observe a different route; approve or reject an action; reload while waiting and resume. Inspect actual MCP and database operations.

### 4.2 Product Launch Analyzer — parallel specialists and deterministic analytics

**Purpose:** evaluate a fictional product launch using independent specialist branches, fan-out/fan-in, LangGraph state reducers, real asynchronous parallel execution and structured data analysis.

**Inputs:** small bundled fictional datasets for products such as a language-learning platform, productivity app or small-business SaaS. Bounded edits to price, demand assumptions, initial investment and recurring costs. No external market or finance APIs. Label all projections as fictional scenario estimates.

```mermaid
flowchart TD
  A[Validated product brief] --> M[Market specialist]
  A --> F[Financial specialist]
  A --> R[Risk specialist]
  M --> J[Aggregate branch results]
  F --> J
  R --> J
  J --> O[Launch recommendation]
```

Market specialist interprets supplied market/competition data. Financial specialist uses Pandas for dataset operations and NumPy for scenario/sensitivity analysis, with deterministic calculations for revenue, costs, margin and break-even where meaningful; the model interprets the calculated results. Risk specialist evaluates supplied assumptions and identifies uncertainties. Branches execute independently and their structured results merge without lost updates. Final synthesis reflects available results and does not invent missing data.

A small simulation option can exercise a recoverable branch failure. Retry appropriate transient failures within limits; if a branch cannot complete, preserve successful results and clearly identify missing analysis or fail if a critical prerequisite is absent. Do not fabricate a complete report.

**Result:** go/conditional go/no-go or insufficient-information recommendation, key assumptions, revenue/cost chart, margin, risks and financial indicators derived from actual calculations. Keep charts limited to useful visuals. Financial values are illustrative.

**Demonstration:** modify costs or demand to change calculated outputs; observe overlapping branch activity and aggregation. Inspect actual Pandas/NumPy operations and a controlled partial failure.

### 4.3 Quality Review Agent — evaluator-optimizer

**Purpose:** turn a feature brief into a structured specification and improve it through evaluation and revision. Demonstrate LLM-as-a-judge, structured feedback, conditional cycles and bounded termination.

**Inputs:** feature briefs such as password reset, order cancellation or notification preferences; bounded feature text, quality threshold and maximum iterations. Rubric: coverage of supplied requirements, verifiable acceptance criteria, consistency, relevant failure cases and avoidance of scope creep. Simulation uses deterministic, state-aware generation and evaluation of supported examples; Live supports bounded custom briefs.

```mermaid
flowchart TD
  A[Feature brief] --> B[Generate specification]
  B --> C[Evaluate and validate]
  C --> D{Acceptance or limit?}
  D -->|Revise| E[Structured feedback]
  E --> B
  D -->|Accepted or stopped| F[Final result and history]
```

The generator produces a typed specification and acceptance criteria. The evaluator returns structured rubric scores, identified issues and actionable revision feedback. Deterministic checks validate schema and required fields. The next generation uses feedback and previous output. Initially allow up to three generation/evaluation cycles (six model calls before any retries; all calls remain subject to limits). Stop on accepted quality criteria, iteration cap, cancellation, time or budget. If not accepted, present the best available version as incomplete/not accepted, with stop reason. Do not imply that an LLM score guarantees correctness or that scores always increase.

**Result:** versions, rubric, issues, revisions and final specification; a simple version selector and score history. No full-featured document editor or diff engine.

**Demonstration:** change threshold or iteration limit; inspect feedback and actual conditional loops, including a run stopping without meeting the target.

### 4.4 Intelligent Project Planner — dynamic supervisor

**Purpose:** demonstrate bounded agent autonomy, task delegation and iterative planning, distinct from the predefined parallel workflow.

**Inputs:** project brief such as e-commerce launch, language-learning app or internal dashboard. Modify target, budget, duration and team size within validated ranges. Bounded free-text goal can be used in Live Mode. Use fictional cost/rate and capacity assumptions, not real project commitments.

```mermaid
flowchart TD
  A[Project objective and constraints] --> S[Supervisor]
  S -->|Delegate| T[Technical specialist]
  S -->|Delegate| R[Resource specialist]
  S -->|Delegate| C[Schedule specialist]
  T --> S
  R --> S
  C --> S
  S -->|Complete or stop| O[Plan and feasibility status]
```

The supervisor returns typed decisions to delegate to an allowed specialist, request revision, or finish. Decisions depend on current state and prior results, not a fixed sequence of specialists. Specialists return typed findings. Deterministic tools calculate costs, capacity and check basic budget, duration and dependency constraints. Use those checks to inform the supervisor; the backend prevents a plan with unresolved constraint violations from being labeled feasible. Reuse earlier findings where appropriate. Bound delegation count and repeated requests; stop with an honest partial or infeasible result if constraints cannot be met. No automatic external actions or arbitrary agent creation.

**Result:** structured plan, milestones, a small timeline/Gantt-style view, resource/cost estimates, assumptions, feasibility and unresolved issues. Show meaningful delegation history with explicit decision summaries, not private reasoning.

**Demonstration:** a tighter budget or shorter schedule leads to a different delegation/revision path or infeasibility. Display the actual selected specialist and state updates on both graph and trace.

## 5. Execution engine and event contract

### 5.1 Shared engine

Implement an asynchronous Python execution manager that validates inputs, checks session/mode authorization, creates runs, invokes the registered LangGraph StateGraph, manages lifecycle/limits and publishes normalized events. Each scenario defines a typed state, nodes, conditional edges and reducers as appropriate. Use a small model adapter boundary with equivalent structured/tool-call contracts for simulated and real providers. Prefer direct deterministic functions for exact calculations, validation and rules. No provider abstraction beyond what the two modes need.

The engine runs in a single backend process initially, with bounded concurrent async tasks. A run is independent of its HTTP/SSE connection; an ordinary browser disconnect does not cancel it. Bound execution duration, input sizes, tool/model calls and iterations; limit concurrency globally and per visitor. CPU-intensive work must not block the event loop unnecessarily. No distributed queue or worker service. On restart, identify orphaned running jobs and mark them failed/interrupted or recover safely where explicitly supported. Persisted human-approval pauses remain resumable across process restarts. Do not promise exactly-once execution of external API requests or automatic recovery of every crash.

### 5.2 Lifecycle and interruption

Canonical run statuses: `created`, `running`, `awaiting_approval`, `completed`, `failed`, `cancelled`, `limit_reached` (with reason/partial result where applicable). Run ID and LangGraph thread ID are unique and associated with the owner session. Validate lifecycle transitions server-side. Only one execution/resume may advance a run at a time.

Use native PostgreSQL checkpointer with `interrupt()` and `Command(resume=...)` or compatible APIs. Keep writes outside nodes that can restart before an interrupt. Record an immutable pending action; validate session, current state, action and decision before resume. Prevent duplicate writes with transaction-backed idempotency. Paused runs do not hold a worker or invoke models. Paid resumes and retries must recheck current authorization and budget; no new paid calls after revocation/expiry. Cancellation stops new work as soon as possible; already-submitted requests may still incur charges. Report this accurately.

### 5.3 Events and metrics

Normalize observed LangGraph stream events and lightweight explicit instrumentation for tools, model calls, MCP, relevant persistence operations and API lifecycle. The persisted event log is the common source for all execution visualizations. Do not treat successful tool completion as proof that an unobserved database operation occurred. Only report checkpoint persistence as successful when confirmed by the actual persistence path.

Each event has a stable schema including run ID, monotonically increasing per-run sequence, UTC timestamp, event type, mode, component and relevant node/invocation identifiers. Include correlation/parent or operation ID for repeated/parallel work, status, duration where measured, and a bounded sanitized payload. Use typed Python/Pydantic and TypeScript contracts. A representative event (illustrative data):

```json
{
  "run_id": "run_example",
  "sequence": 12,
  "timestamp": "2026-01-01T10:00:00Z",
  "type": "tool.completed",
  "mode": "simulation",
  "component": "python_tools",
  "node_id": "check_policy",
  "operation_id": "op_03",
  "duration_ms": 8.4,
  "data": {"eligible": true, "currency": "EUR", "refund_amount": "899.00"}
}
```

Final API contract may refine field names but retain semantics. Event families:

| Family | Representative events |
|---|---|
| Run | `workflow.started`, `workflow.interrupted`, `workflow.resumed`, `workflow.completed`, `workflow.failed`, `workflow.cancelled`, `workflow.limit_reached` |
| Graph | `node.started`, `node.completed`, `node.failed`, `route.selected`, `state.updated` |
| Model | `model.started`, `model.completed`, `model.failed`, usage and decision metadata |
| Tools | `tool.started`, `tool.completed`, `tool.failed`, `mcp.tool.called` and result/failure |
| Data | Relevant `database.query.started/completed`, `checkpoint.saved`, analytics operations |
| Recovery | Retry events and explicit stop reasons |

Events remain ordered and reconnectable per run, but their sequence is not a claim that parallel operations executed serially. Durations use measured intervals. Record actual provider-reported token usage where available, including billable reasoning tokens as applicable; distinguish zero, unavailable and estimated values. Simulation has zero API cost and does not report fabricated billable tokens. Cost estimates use versioned model prices. Avoid recording every internal library call or SQL statement, streaming private reasoning, or duplicating entire state snapshots unnecessarily.

Visitor metrics show technical usage such as provider-reported input and output tokens, model calls and execution duration. Public event payloads omit operational financial fields. Budget events are hidden from the workspace views, including the Inspector, Trace and timeline. Fictional scenario inputs and results retain their domain-specific figures.

### 5.4 Live Architecture View

Represent actual components used by the selected run: Next.js/React, FastAPI, LangGraph, simulated model or OpenAI, relevant LangChain integration, direct Python tools, MCP client/server, PostgreSQL, Pandas/NumPy and SSE. Model libraries and protocol clients as logical components rather than falsely depicting each as a separately deployed service. Telegram is shown in access approval context, not as part of ordinary model calls. The global architecture page can include all configured components; per-run diagrams emphasize only applicable ones.

Map observed events to active components and directed edges, with request/response indicators where instrumented. Preserve real parallelism and repeated operations. An inactive or uninstrumented component must not be animated as active. Shared inspector provides observed operation details and explanatory context. Reuse graph rendering, event store, selection behavior and animation primitives across views. This is scoped execution observability, not a comprehensive distributed tracer or monitoring dashboard.

## 6. API, sessions and persistence

### 6.1 API and streaming

Use REST for commands and SSE for execution events. Proposed endpoints (names may be refined during implementation):

| Method and path | Purpose |
|---|---|
| `GET /workflows` | List scenario metadata and presets |
| `POST /runs` | Validate input, authorize and start a run |
| `GET /runs` | Current visitor's recent runs |
| `GET /runs/{id}` | Current run status, result and pending action |
| `GET /runs/{id}/events` | Authorized SSE event stream |
| `POST /runs/{id}/resume` | Approve/reject pending scenario action |
| `POST /runs/{id}/cancel` | Request cancellation |
| `POST /access/requests` | Request Live access |
| `GET /access/status` | Current session request/grant status and limits |
| `POST /webhooks/telegram` | Receive authenticated Telegram updates |
| `GET /health` | Minimal service readiness/health |

SSE supports reconnect with a sequence cursor or `Last-Event-ID`, resending missing persisted events before continuing with new events. Avoid missing events at the history-to-live boundary. Frontend deduplicates by run ID and sequence; reconnect does not restart the graph or bill another call. Use heartbeat messages where appropriate. Fetch authoritative run status after reconnection. Keep access-request status updated via lightweight polling while pending; no additional SSE connection required.

Return consistent typed errors and user-safe localized descriptions. Never return secrets, raw provider errors containing private data or stack traces to visitors.

### 6.2 Anonymous sessions

Use a high-entropy opaque session identifier in a secure `HttpOnly` cookie, backed by server-side session records. No accounts or login. Establish the session before creating runs or requests. Authorization checks apply to every read, event stream, mutation, resume and cancellation; knowing a run ID is insufficient. Grants belong to the same visitor session, not a name, company or IP address. A different browser or deleted session cookie does not automatically recover access.

Production frontend and API are distinct HTTPS origins on the same site, proposed as `agentflow.ruyguerra.dev` and `api.agentflow.ruyguerra.dev`. Use an API-host-only cookie, suitable SameSite settings, credentialed requests/SSE, exact-origin CORS and origin/CSRF protection on browser mutations. Do not use wildcard credentialed CORS or broad parent-domain cookies. Telegram webhooks use separate authentication. Local development may use localhost-specific settings without weakening production.

### 6.3 Persistence model

Use ordinary PostgreSQL through `DATABASE_URL`, independently of the hosting provider. Manage application schema changes with versioned migrations; LangGraph manages its own checkpoint tables. Use an appropriately small connection pool.

| Logical entity | Purpose |
|---|---|
| `visitor_sessions` | Anonymous visitor session and expiry |
| `workflow_runs` | Ownership, input, mode, locale, lifecycle, result and timing |
| `execution_events` | Ordered, bounded, sanitized per-run events |
| `access_requests` | Request identity fields and review state |
| `access_grants` | Session authorization, expiry, usage and revocation |
| `llm_usage` | Provider usage and estimated/conservative accounted cost |
| `budget_reservations` | Outstanding financial commitments |
| `app_settings` | Live enablement and configurable operational limits |
| `orders`, `shipments`, `payments` | Fictional retailer fixtures |
| `simulated_actions` | Isolated demo writes and idempotency |
| LangGraph-managed tables | Durable checkpoints |

These are logical entities; combine tables if simpler without compromising isolation or budget consistency. Product datasets can remain bundled CSV/JSON. No pgvector or Supabase-specific auth/storage/realtime dependencies.

Retain terminal visitor runs for seven days after completion or termination. Remove related events, LangGraph checkpoint data and fictional actions together. Preserve queued and running executions and any approval whose session can still resume it. An abandoned approval is eligible once its session expires and the run is at least seven days old. Preserve runs with unresolved reservations or pending provider attempts. Remove unused expired sessions after a one-day grace period. Delete access request records, including submitted identity details, seven days after submission once the review window is closed. Telegram messages follow Telegram’s retention controls.

Run cleanup at backend startup and opportunistically when establishing a visitor session, at most once per hour during normal operation. Limit each pass to 200 runs, 200 requests and 200 sessions. Keep financial ledgers, grants and required grant session references independently so visitor cleanup cannot reverse costs, restore consumed allowances or undo revocations.

## 7. Live access via Telegram

### 7.1 Visitor flow

Live Mode is visible but locked until authorized. Approved access is complimentary. Free Simulation remains available independently. Visitor opens a simple request modal containing required full name and company, and optional LinkedIn profile URL. Explain purpose, forwarding to the owner via Telegram, duration and execution limits before submission. No email, password, signup or code entry. Treat these values as self-reported, not verified identities. Validate field lengths and optional URL; do not fetch arbitrary submitted URLs.

Persist the request and immediately attempt a private Telegram bot notification containing the submitted fields, timestamp and proposed grant limits, with Approve and Reject inline buttons. Report a delivery failure honestly and permit a bounded retry. Keep one outstanding request per session and prevent spam. Avoid leaking access-request details into ordinary workflow traces.

The owner receives the notification on their phone and approves/rejects directly in Telegram. The backend validates and records the decision. When approved, the requesting browser automatically obtains Live access through its existing session, including on subsequent visits within validity. While waiting, visitors may continue Simulation. The UI shows pending, approved, rejected, expired, revoked or unavailable status, remaining executions and expiration. Visitor-facing pages and messages omit API costs, budgets, monetary limits, spending and reservations. Financial denials use localized access-limit messages. No guarantee of an immediate human response; delivery depends on service and device availability.

### 7.2 Grant and owner controls

Approved decisions: validity **24 hours from approval**, with both execution-count and monetary limits; name/company required and LinkedIn optional. Use a single configurable default grant policy, not a complicated approval editor.

Owner bot capabilities: approve/reject pending requests; view status, monthly use and outstanding reservations; view pending requests and active grants; revoke an individual grant; enable/disable Live Mode globally. Proposed commands: `/status`, `/usage`, `/requests`, `/access`, `/disable`, `/enable`. Commands and inline actions can share one small handler. Disable prevents new paid calls, including from active runs, but cannot undo already submitted provider requests. No web admin panel.

Use the official Telegram Bot API over HTTPS (HTTPX); register a webhook with a secret token. Validate webhook secret, allowlisted numeric owner user/chat IDs and expected callback payload. Use opaque request/grant IDs and server-side state checks. Authenticate all owner commands and callbacks; process repeated updates/decisions idempotently and acknowledge callbacks. Never expose bot token in client code or logs. Store credentials in environment variables. One private bot, not another hosted service. A local fake notifier supports development without sending messages.

## 8. Budget, abuse prevention and failure handling

### 8.1 Initial configurable values

The owner approved dual limits and 24-hour validity. The numerical amounts and call caps below are starting proposals, not measured usage or immutable requirements.

| Parameter | Initial default |
|---|---:|
| Global monthly AI API budget | USD 5.00 |
| Monetary limit per grant | USD 0.25 |
| New Live runs per grant | 5 |
| Grant validity | 24 hours |

| Workflow | Maximum model calls per run | Maximum reserved cost per run |
|---|---:|---:|
| Customer Support | 6 | USD 0.04 |
| Product Launch | 6 | USD 0.05 |
| Quality Review | 6 | USD 0.05 |
| Project Planner | 12 | USD 0.08 |

Tune these after a few authorized Live executions. Count all real provider attempts, including retries. A run consumes one execution allowance when accepted for Live execution; resuming the same run does not consume another execution allowance but still consumes budget for subsequent calls. Do not imply that five executions are guaranteed: the monetary limit or global budget may be exhausted sooner.

### 8.2 Budget Guard

Live is disabled by default until explicitly configured. The backend is the authority on cost and permissions. Before accepting a new Live run, atomically check the global enable flag, valid grant, remaining execution allowance, global and individual budget including outstanding reservations, and concurrency. Reserve the conservative run cap or a smaller supported upper bound and increment the run allowance in one database transaction. Concurrent requests must not oversubscribe budgets. Use integer monetary units or exact decimal arithmetic, not binary floating-point.

Before every paid model attempt, recheck current grant/global policy and ensure the worst-case cost fits the remaining reserved budget. Bound input/context and billable output tokens, including reasoning tokens where applicable. Use an explicit allowlisted model and current verified price configuration; account for retry attempts. Reconcile completed calls using provider-reported usage and release unused reservation at safe terminal points. On an approval pause, release unused reservations if appropriate and reacquire atomically on resume. Unknown or ambiguous provider outcomes must remain conservatively accounted for until reconciled; do not assume zero charge after timeout or crash. Do not enable uncontrolled SDK retries. Handle month rollover without losing outstanding commitments or counting them twice. Use a documented UTC monthly accounting boundary.

Display estimated consumption and available financial allowance in the private Telegram administration interface. Budget controls apply to this application's accounted API usage; provider taxes, price changes, external use of the same key and unreported charges are outside that calculation. Use a dedicated API project/key where possible and provider-side controls as defense in depth, not the sole safeguard. Fail closed if usage/pricing configuration or financial persistence is unavailable. Never run paid requests merely to test deployment or on page load.

### 8.3 Basic security and resource protection

- Strict server-side input validation, bounded lengths/ranges, typed tool arguments and allowlisted actions. No arbitrary code execution, filesystem/shell access, arbitrary SQL, arbitrary outbound tool URLs or untrusted MCP servers.
- Separate model suggestions from authorization and deterministic business rules; model text cannot override security, approval or budget constraints.
- Parameterized SQL, least-privilege database access where practical, secrets in environment configuration, sanitized logs/events and explicit session ownership.
- Bound concurrent runs, model/tool calls, recursion/iterations, input/output sizes and timeouts. Rate-limit public runs and access requests per session and coarse network source; enforce a small global ceiling. No paid calls from Simulation.
- Retry only appropriate transient errors, within time, call and cost limits. Validation errors, missing permission and insufficient budget do not trigger retries. Return useful partial results only when clearly labeled.
- Keep dependencies locked and choose supported versions. No exhaustive security audit or broad adversarial test campaign; validate the real access, spending and session boundaries.

## 9. Technology and deployment architecture

### 9.1 Topology

```mermaid
flowchart TD
  V[Visitor browser] --> F[Next.js on Vercel]
  F -. serves frontend .-> V
  V <-->|REST and SSE| A[FastAPI on Render]
  A --> E[Shared execution engine / LangGraph]
  E --> M[Model adapter]
  M --> S[Deterministic simulated model]
  M --> O[OpenAI API: Live only]
  E --> P[Direct Python tools / analytics]
  E --> C[MCP client]
  C <-->|Local stdio| X[MCP server]
  X --> D[(PostgreSQL)]
  E --> D
  P --> D
  A --> D
  A <-->|API and webhook| T[Telegram Bot API]
  T <--> H[Owner phone]
```

One modular Python backend deployed with one ASGI worker initially. The MCP server is a local subprocess in the same service environment using the real MCP protocol over `stdio`, with a small lifecycle-managed client. It exposes only the three allowed read tools. Reuse the database connection configuration and avoid unbounded subprocess creation. No public MCP server or second hosting bill. If deployment constraints require an alternative local MCP transport, preserve actual protocol usage and document the reason.

### 9.2 Stack baseline

| Layer | Technologies |
|---|---|
| Frontend | Next.js App Router, React, TypeScript strict, Tailwind CSS, customized shadcn/ui |
| Visualization | `@xyflow/react` (React Flow), Motion, CSS/SVG, Recharts |
| UI support | next-intl, next-themes, Lucide, Zod, TanStack Query, Zustand where useful |
| Backend | Python, FastAPI, Pydantic, Uvicorn, uv, HTTPX |
| Agentic AI | LangGraph, LangChain Core, LangChain OpenAI, OpenAI Responses API via a compatible adapter |
| MCP | MCP Python SDK, LangChain MCP adapters or compatible minimal client |
| Analytics | Pandas, NumPy |
| Persistence | PostgreSQL, Psycopg 3, LangGraph PostgreSQL checkpointer |
| Validation | Pytest, Ruff, Vitest, React Testing Library, a small Playwright smoke scope |
| Infrastructure | Docker Compose, GitHub, GitHub Actions, Vercel, Render, hosted PostgreSQL |

Choose compatible, maintained versions at bootstrap and pin lockfiles. Do not force a library where native functionality suffices. Model selection is configurable per scenario. Start with an inexpensive supported model that handles tool calling and structured outputs; test representative Live runs and use a more capable model only where necessary. Model IDs and prices discussed during planning are not binding; verify them against current official API documentation before configuring paid use. No automatic multi-model routing.

### 9.3 Repository and local operation

```text
agentflow-lab/
  frontend/
    src/{app,components,features,lib}/
    messages/
    tests/
  backend/
    app/{api,engine,workflows,integrations,persistence}/
    app/workflows/{customer_support,product_launch,quality_review,project_planner}/
    migrations/
    tests/
  scripts/
  .github/workflows/
  docker-compose.yml
  .env.example
  README.md
  SPEC.md
  IMPLEMENTATION_PLAN.md
  AGENTS.md
```

This layout is illustrative; create directories when needed. Use a single monorepo. Local development runs Next.js and FastAPI with PostgreSQL in Docker (default localhost ports 3000, 8000, 5432, configurable if occupied). Provide `scripts/start-local.sh` and `scripts/stop-local.sh`, deterministic seed data and concise setup instructions. Simulation must work without OpenAI or Telegram credentials. Default paid execution off. Document required configuration without committing secret values.

### 9.4 Hosting and operating cost

| Service | Proposed configuration |
|---|---|
| Frontend | Vercel Hobby, subject to personal portfolio terms and available quota |
| Backend | Render Free initially or Starter if explicitly authorized |
| Database | Supabase Free or Neon Free, selected at deployment |
| OpenAI | Dedicated API configuration, usage budget initially USD 5/month |
| Telegram | Official bot integration, no extra hosting |
| CI | GitHub Actions within available free allowance |

Canonical website: `https://agentflow.ruyguerra.dev`. Proposed API: `https://api.agentflow.ruyguerra.dev`, with Telegram webhook under `/webhooks/telegram`. Configure DNS, HTTPS, CORS and cookies for the actual deployed origins. Confirm available custom domain quotas. The visitor uses the frontend URL; API subdomain is an implementation detail. Avoid duplicate public aliases where practical.

Planning cost target: approximately USD 0–5/month with free hosting or USD 7–12/month if a USD 7 backend plan is selected. These are historical planning estimates, not verified current quotes or guarantees; exclude taxes and quota overages. Free backend cold starts and database inactivity can affect the demonstration. Show real startup/connectivity status. Optional Replay can provide a backend-independent recorded demonstration. Do not generate artificial keep-alive traffic to evade free-tier policies.

Check actual memory on the selected backend instance with representative runs; use one worker, small pools, lazy heavy imports and bounded MCP processes. A small practical measurement is sufficient. Verify pricing, terms, available account/project quotas, domain availability and model costs at deployment. Prefer legitimate free resources and alternative providers. Additional accounts or resources may be considered only when permitted by the relevant terms; do not rely on circumventing quotas. No paid plan, paid API validation, or recurring expenditure is authorized by this specification alone.

## 10. Validation and release acceptance

Tests must be focused, risk-proportionate and inexpensive. Use simulated models for automated tests; avoid exhaustive combinations, arbitrary coverage targets, large load campaigns, formal audits, repeated certification and redundant reports. Validate changed functionality and directly affected critical regressions. CI should provide small, meaningful checks (backend lint/tests, frontend lint/typecheck/tests/build, and essential integration/smoke checks). Do not require paid API calls in CI.

The following are functional release acceptance outcomes, not a requirement for a separate audit or numerous test suites:

| Area | Essential acceptance outcome |
|---|---|
| Public demo | Anonymous visitor can immediately launch and modify all four workflows; Simulation makes no paid calls |
| Support | Real MCP tool call, alternative route, persisted approval, resume/reject, no duplicate simulated write |
| Parallel analysis | Independent branches execute concurrently; correct deterministic calculations; honest handling of partial failure |
| Quality review | Actual feedback-driven revision; bounded termination; incomplete result labeled correctly |
| Planner | Supervisor makes state-dependent specialist selections and respects feasibility/stop conditions |
| Visualization | Graph/architecture/trace/inspector share actual observed events; no fabricated execution, timing or usage |
| Persistence | Reconnect without losing or duplicating events; reopen own pending run and resume from persisted state |
| Access | Request reaches owner's Telegram; approve/reject updates visitor; expiry/revocation/disable enforced; unrelated session denied |
| Spending | Atomic reservations prevent oversubscription; denied/expired grants and Simulation cannot call paid provider; failures accounted conservatively |
| UX | Three languages, both themes, responsive workspace, usable motion and understandable mode labels |
| Real AI | Each workflow demonstrates a representative authorized Live run with real structured output/tool or routing behavior; no guarantee of identical outputs |
| Deployment | Public canonical URL, API streaming, database persistence and Telegram flow work; secrets absent from public assets |
| Documentation | English README explains setup, patterns, architecture, modes, limits and known constraints |

Use the smallest practical test set that establishes these outcomes. A handful of representative paid executions, separately authorized, is sufficient. Record concise results and limitations, not extensive evidence dossiers. An optional feature that is not implemented is documented as absent, not a release blocker.

## 11. Documentation and open decisions

Maintain four main documents: `README.md` for public overview/setup, `SPEC.md` for product and technical requirements, `IMPLEMENTATION_PLAN.md` for milestones and task acceptance, and `AGENTS.md` for Codex working instructions. Avoid duplicating architecture or requirements across files. Additional documentation is justified only by a practical need.

The next planning stage defines milestones and self-contained tasks. Prefer one new Codex session per task, a coherent functional commit when appropriate, and concise validation. Do not start implementation before the owner approves the plan.

| Decision | Status |
|---|---|
| Four scenarios, modes, visual design direction, Telegram, languages, themes, public domain | Approved planning baseline |
| MCP local integration and shared event-driven architecture | Included in baseline |
| Supabase vs Neon; free vs paid backend; API subdomain quota | Resolve at deployment; no purchase implied |
| Exact dependency versions, actual schema/endpoint names | Resolve during bootstrap/implementation within this specification |
| Default prices, budget amounts, per-run caps, retention details and concurrency/time limits | Configurable initial proposals; refine with focused validation |
| Model identifier and provider price table | Verify before paid execution |
| Replay, Guided Demo, trace export, execution comparison | Optional; assess after required scope |

The release is successful when recruiters can quickly understand and experiment with a real agentic software system, technical visitors can inspect credible execution evidence, and the owner can operate it at low cost without complex administration. Do not trade completion for speculative sophistication.
