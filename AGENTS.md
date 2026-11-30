# AGENTS.md — AgentFlow Lab

Instructions for Codex and other coding agents working in this repository. Apply these throughout the project.

## 1. Mission and authoritative documents

AgentFlow Lab is a small, visually distinctive portfolio application demonstrating genuine agentic AI engineering. Prioritize a finished, understandable product over speculative sophistication. Technical depth belongs in the workflows, actual tools, state, event-driven visualization and safe model execution—not in infrastructure or process overhead.

Read this file, `SPEC.md` (requirements), `IMPLEMENTATION_PLAN.md` (tasks/status), and relevant code before starting. `README.md` is the public setup/overview. Do not duplicate these documents. If a material conflict exists, explain it to the owner rather than silently expanding the agreed scope. The owner's latest explicit instructions take precedence over project planning defaults.

## 2. One task, one session

- Work only on the task the owner assigns. A new Codex session is preferred for every task. Do not ask the owner to repeat decisions already recorded in the repository.
- Inspect existing files and `git status` before editing. Preserve unrelated work. If the repository is not yet initialized, do so only when assigned bootstrap.
- Implement a coherent, working change; do not split routine implementation into unnecessary subtasks, verification sessions or approval gates. Resolve ordinary technical details yourself within the specification. Ask only for a material scope decision, unavailable prerequisite, irreversible action or explicit authorization (e.g. spending/production).
- Do not automatically start the next task. At the end, update the plan status and provide a concise report. Use `Ready for review` unless owner acceptance is explicit or delegated; `Complete` is not a synonym for code written.
- Commit a coherent task change when the owner instructs; push only when authorized. Do not make unrelated formatting changes, revert others' changes, force-push, rewrite history or delete real data without explicit authorization.

## 3. Keep the application simple

- Single modular Python/FastAPI backend, single Next.js frontend and PostgreSQL. Reuse the shared engine, UI workspace, event store and visualization primitives. No distributed queue, microservices, generic workflow editor, multi-provider framework, web admin dashboard or extra commercial features.
- Use idiomatic typed Python and strict TypeScript. Prefer clear functions and small modules over layered abstractions with no present purpose. Add dependencies only when useful; pin compatible versions and lockfiles. Do not update unrelated dependencies just because a newer release exists.
- Use deterministic code for exact calculations, permissions, eligibility, validation and feasibility. Use LLMs for interpretation, tool selection, evaluation, synthesis and dynamic delegation. Do not create agents simply to increase their count.
- All four graphs share the same execution/model contracts. Simulation runs actual LangGraph, real permitted Python/MCP tools and real persistence; only model responses are simulated. No recorded event script pretending to be a live simulation. Replay, if later authorized, is explicitly recorded and genuine.
- Use the real MCP protocol for the small read-only tool set; keep it local and lifecycle-managed. No arbitrary MCP endpoints, shell/code execution, untrusted outbound URLs or arbitrary SQL.

## 4. Visual quality and authenticity

- The visual experience is a primary deliverable: distinctive, polished, intuitive, responsive, with purposeful animations, good hierarchy and both light/dark themes. Avoid generic admin-dashboard appearance and unnecessary custom UI frameworks.
- Workflow View, Live Architecture View, Inspector, trace and metrics use the same actual observed events. Never fabricate model decisions, tool/database calls, checkpoints, timings, concurrency, scores, tokens or cost. Instrument meaningful operations; do not monitor every internal library call.
- Frontend presentation can pace real events for clarity, never artificially delay the backend. Preserve actual timings, parallel activity and authoritative status. Respect reduced motion, keyboard/focus usability and contrast. Homepage animations are illustrative; execution animations are not.
- Provide ready-to-run examples and bounded editable parameters. Free Simulation is default, unmistakably labeled; Live is locked until authorization. Explain engineering concepts in plain language; technical detail is available on demand.
- Public UI and human-facing examples/results: English, Italian and Brazilian Portuguese. Code, technical IDs, event names, JSON keys and repository documentation: English. Localize new UI strings when introduced, rather than creating a large cleanup burden. Avoid paid translation or regeneration on language switch.
- Do not show private model reasoning, credentials, personal access-request details or other visitors' data. Only show explicit decisions, inputs/outputs and relevant observable state.

## 5. Security, financial controls and external actions

- Simulation must work without OpenAI or Telegram credentials. Live is off by default. Every real model attempt must pass current server-side authorization and budget checks; no frontend flag or model instruction can bypass them.
- Never send paid API calls, buy/upgrade hosting, modify DNS or production resources, send real Telegram notifications, or enable public paid execution without explicit owner authorization for that action/scope. Approval of a task or plan is not authorization to spend. Do not use any existing API key merely because it is available. If validation requires payment, state expected scope/cost and request authorization.
- Enforce anonymous session ownership on every run/read/stream/mutation and on grants. Protect browser mutations and Telegram webhook/owner commands. Keep credentials in environment configuration, out of code, logs, traces and reports. Use local fake notifier and mock model responses for routine checks.
- Use atomic database budget reservations and exact monetary arithmetic; account for attempts, concurrency, pending/unknown usage, current expiry/revocation/disable and resume. Never silently release uncertain charges or reset spend via cleanup. Fail closed if policy, pricing or financial persistence is unavailable.
- Validate model/tool outputs and allowed actions; isolate fictional fixtures and demo writes. No real refunds/payments/cancellations. Use persisted HITL with idempotent writes and no duplicated actions on resume. Limits and retries must be bounded. No paid fallback from Simulation.
- Prefer free, legitimate hosting resources. Verify current official pricing, quotas and terms before selecting services, models or paid settings. Keep the database provider portable. Do not evade free-tier policies or generate artificial keep-alive traffic. Use another legitimate provider/account/resource only where its terms permit.

## 6. Validation — deliberately focused

**The owner does not want exhaustive testing or rigid audits that delay delivery.** This is a project constraint, not a suggestion.

- Write a small set of useful tests for the changed behavior and the meaningful risks. Prioritize main graph routes, real MCP, persistent approval/resume, event integrity/reconnect, session isolation and financial protection where affected. Use deterministic models and provider doubles in automated tests.
- Use a focused integration check when a unit test cannot demonstrate a real boundary (e.g. PostgreSQL transactions, actual MCP protocol, persisted resume). A short manual browser smoke is sufficient for many visual changes. Avoid duplicate tests at unit, API and E2E levels if they establish the same fact.
- Run relevant existing tests and appropriate lint/typecheck/build checks for changed code. Do not rerun unrelated suites repeatedly, perform large load tests, create exhaustive permutations, require arbitrary coverage percentages, run formal audits or generate extensive evidence reports. Normal lightweight CI can run its configured checks; do not turn it into a certification pipeline.
- If a check fails, investigate and fix the relevant cause. Do not expand into unrelated work or hide failures. Record a genuine blocker/limitation succinctly. A failed or not-run check must not be reported as passed.
- Paid Live validation occurs only with explicit owner authorization, representative runs and an agreed budget. No calls in CI. A few actual model runs are sufficient; no repeated evaluation campaigns. At release, reuse already established task evidence rather than re-certifying everything.

## 7. Repository and completion report

Follow the existing repository layout. Keep local startup/stop scripts usable, migrations versioned and reproducible, and sample data isolated. Update only documentation affected by the task. Never copy secrets or private information into documentation. Do not create separate validation reports, task dossiers or new planning files unless a practical need is approved.

At the end of each task, report in a compact format (English is fine):

```text
Task: <ID and title>
Status: Ready for review / Complete / Blocked
Implemented: <short summary of actual changes>
Validation: <commands/checks actually run and outcomes>
Blockers / limitations: <only material items, or none>
Paid calls / external changes: <what actually occurred; none if none>
Git: <commit/push/working-tree state as applicable>
```

State any decision that materially deviates from the specification or task. Do not promise follow-up work, claim unperformed validation, or call a blocked task complete. Stop after the assigned task. Do not create a new backlog of hypothetical improvements.

**Default decision rule:** choose the simplest implementation that demonstrably meets the agreed requirements and preserves real execution, professional UX, safety and cost control.
