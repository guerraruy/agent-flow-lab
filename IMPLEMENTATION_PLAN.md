# AgentFlow Lab — Implementation Plan

**Version:** 1.0  
**Status:** Public release complete\
**Requirements:** [SPEC.md](SPEC.md) (approved planning baseline)  
**Working instructions:** [AGENTS.md](AGENTS.md)

## 1. Delivery strategy

Build a small, runnable vertical slice first, then reuse it for the other workflows. The first internal MVP consists of Customer Support and Product Launch in Simulation Mode with the shared visual workspace. The portfolio release includes all four workflows, restricted Live Mode, Telegram administration and the public deployment. The MVP is an internal checkpoint, not a separate release or certification exercise.

Each task is a coherent unit for one fresh Codex session. Implement its acceptance outcomes, run the smallest useful set of checks, report the results, and stop. A milestone is complete when its required tasks are accepted; no separate milestone audit is required. Do not start a later task unless the owner requests it. Commit and push only under the owner's instructions (one coherent commit per completed task is a useful default when requested).

The specification is authoritative. The numerical defaults, library versions, hosting provider choices and model pricing remain configurable/open as described there. No paid calls, service purchase, production change or use of real credentials is implied by this plan. Keep Live disabled until separately authorized.

## 2. Roadmap and status

| Milestone | Task | Deliverable | Depends on | Status |
|---|---|---|---|---|
| M0 — Foundation (Complete) | 0.1 | Runnable monorepo and local setup | — | Complete |
| M1 — Core vertical slice (Complete) | 1.1 | Engine, persistence, sessions, REST/SSE and initial Support graph | 0.1 | Complete |
| M1 — Core vertical slice (Complete) | 1.2 | Visual workspace, event-driven graph/architecture and public shell | 1.1 | Complete |
| M2 — Internal MVP (Complete) | 2.1 | Complete Customer Support, real MCP and durable HITL | 1.2 | Complete |
| M2 — Internal MVP (Complete) | 2.2 | Parallel Product Launch and deterministic analytics | 2.1 | Complete |
| M3 — Workflow catalogue (Complete) | 3.1 | Quality Review evaluator-optimizer | 2.2 | Complete |
| M3 — Workflow catalogue (Complete) | 3.2 | Intelligent Project Planner supervisor | 3.1 | Complete |
| M4 — Restricted Live (Complete) | 4.1 | Budget guard, grant policy and protected real-model adapter | 3.2 | Complete |
| M4 — Restricted Live (Complete) | 4.2 | Telegram request/approval, owner controls and visitor access UI | 4.1 | Complete |
| M5 — Portfolio experience (Complete) | 5.1 | Visual/UX completion, localization, retention and public documentation | 4.2 | Complete |
| M6 — Release (Complete) | 6.1 | Free/authorized hosting setup, canonical domain and hosted smoke | 5.1 | Complete — hosted Simulation, SSE reconnect, same-session approval and automatic startup from confirmed Render spin-down passed. |
| M6 — Release (Complete) | 6.2 | Authorized representative Live validation and release closure | 6.1 | Complete — owner accepted all four hosted Live validations. The public application, repository, contextual source links and README links were verified signed out. Accounted validation cost was USD 0.0027917. The owner restored the USD 5.00 monthly cap. Live remains disabled and both validation grants are revoked. The owner accepted the limitation on direct browser inspection of saved Live runs. |

**Required scope:** 12 tasks across 7 milestones. Optional enhancements are outside this baseline and are considered only after the required release is working. Dependencies describe the intended order, not an instruction to parallelize sessions. If a task proves larger than expected, discuss a small scope adjustment with the owner; do not generate a chain of verification-only subtasks.

**Post-release UX — Complete.** Present Live Mode as complimentary with approval. Keep operational financial details private and retain technical usage, remaining executions and expiration in the visitor interface.

## 3. Task definitions

Each acceptance list below describes observable behavior, not a separate exhaustive test suite. Reuse useful existing automated checks; avoid testing the same behavior repeatedly at multiple levels. Manual checks are appropriate for visual design and deployment. Use isolated local test data, and never rely on hosted state during routine development.

### M0 — Foundation

#### Task 0.1 — Bootstrap the monorepo

**Objective:** establish a working local application and a concise engineering baseline, without implementing the agent platform yet.

**Scope:**
- Inspect the repository; preserve existing owner files, including the three planning documents. Initialize only missing parts. Use the repository layout in SPEC §9.3 as a guide.
- Bootstrap Next.js App Router with strict TypeScript and Tailwind, FastAPI with Python/uv, and local PostgreSQL through Docker Compose. Select maintained compatible runtime/dependency versions, pin lockfiles, and add libraries only as needed. Do not install every future dependency upfront.
- Add minimal frontend shell, backend health endpoint, a database connection/readiness check and migration mechanism, `.env.example`, `.gitignore`, configurable local ports and `scripts/start-local.sh` / `scripts/stop-local.sh`. Keep secrets out of the repo.
- Establish locale/theme foundations (en, it, pt-BR; light/dark/system) without building the final UI. Add a small CI workflow for lint/typecheck/build and focused tests, with no paid credentials or external calls. Add a short README with setup and project purpose, to be expanded later.

**Acceptance:** a fresh local setup can start/stop the three components; frontend loads; backend and database are reachable; the project starts with no OpenAI/Telegram credentials and Live disabled; lockfiles and basic CI configuration are present.

**Focused validation:** one local startup/health check, backend focused test, frontend lint/typecheck/build or equivalent bootstrap checks. No full end-to-end suite or hosted deployment.

**Deliverable:** runnable skeleton, local scripts, configuration, CI, initial README. Confirm chosen versions and setup commands in the task report.

### M1 — Core vertical slice

#### Task 1.1 — Shared execution engine and initial real Simulation run

**Objective:** prove a real Python/LangGraph run can be created, persisted, streamed and reopened independently of the frontend.

**Scope:**
- Introduce the small scenario registry, typed input/state/output contracts, async execution manager, lifecycle, deterministic model adapter and normalized event contract (SPEC §§3–6). Build a minimal actual Customer Support read-only path (order/status lookup and an alternate missing/unsupported path), using real Python functions and fictional seeded data. This is the first slice of the eventual graph, not a throwaway demo.
- Establish PostgreSQL run/event storage and native LangGraph checkpointer; high-entropy anonymous session cookies and ownership checks. Add the scenario metadata, create/list/read, SSE and cancel endpoints; add resume when HITL is completed. Restrict credentialed CORS and browser mutations as specified.
- Implement ordered persisted events, operation correlation, replay of missing events on reconnect without a history/live gap, status lookup, bounded concurrency/time/input/call limits and safe orphan-run handling. Use measured durations and actual observed events; Simulation emits zero paid usage. Include minimal sanitized instrumentation for actual model/tool/database/checkpoint activity.
- No real model call path yet. Live requests must be refused server-side.

**Acceptance:** editable input produces distinct real graph results; run can continue after SSE disconnect; reconnect recovers missed events without duplicate processing; session cannot inspect or cancel another visitor's run; cancellation and relevant limits prevent new work; actual PostgreSQL state/events exist and no paid API is used.

**Focused validation:** a representative PostgreSQL-backed run, alternate route, SSE reconnect/ownership checks and a bounded cancellation or limit case. Use the same tests where they cover several outcomes. No concurrency stress campaign.

**Deliverable:** reusable engine, API and typed event contract; initial Support graph; application schema and seed data; brief notes on contract decisions where needed.

#### Task 1.2 — Shared visual workspace and public shell

**Objective:** make the vertical slice understandable and impressive in a browser, with actual backend-driven visuals.

**Scope:**
- Build the Home page, scenario navigation, common workspace and configurable preset form. Only available workflows are runnable; mark unfinished ones honestly. Set the intended visual identity, light/dark styling and localization pattern; finish cross-page polish in 5.1.
- Use React Flow and appropriate CSS/SVG/Motion for Workflow View and Live Architecture View. Provide synchronized Trace and shared Inspector, timeline/metrics, result panel, selection, zoom/fit, and basic responsive layout. Use a single typed event store and SSE client with reconnect/deduplication and authoritative status refresh.
- Implement presentation speed (slow/normal/fast/immediate) through a small client-side event queue, keeping real timings intact and concurrent events visibly concurrent. No backend sleeps or fabricated activity. Label Simulation clearly; keep Live locked.
- Add short contextual explanations and provide a pattern for actual source links. Show honest loading/cold-start, disconnect and failure states. Persist locale/theme preferences, not secrets.

**Acceptance:** running the real Support slice from the browser updates both graphs, trace, inspector and results from actual events; changed input changes the outcome; switching tabs does not restart the run; no static fabricated run is used; keyboard/reduced-motion basics work; the interface has a clear path to a first run.

**Focused validation:** a small frontend event-reducer/reconnect test and a browser smoke against the local backend. Visually inspect representative desktop and mobile layouts and both themes; fix material issues, not pixel-perfect details.

**Deliverable:** reusable, animated workspace and initial portfolio interface. Extend this workspace rather than duplicating it per scenario.

### M2 — Internal MVP

#### Task 2.1 — Complete Customer Support, MCP and persistent approval

**Objective:** demonstrate model-selected tools, conditional routing, real local MCP and durable human-in-the-loop behavior.

**Scope:** implement SPEC §4.1 using approximately 3–5 curated editable presets. Add real MCP server/client (local stdio) for `get_order`, `get_shipment`, `get_payment_status`; keep other policy/calculation/write tools direct Python. Use actual protocol messages, bounded subprocess lifecycle and observed MCP/database instrumentation. Keep fictional base fixtures immutable and isolate run/session data. Apply exact currency arithmetic and deterministic policy rules. Add the LangGraph interrupt/resume flow, immutable pending-action payload, approval/rejection UI, idempotent simulated write and recovery from same-session reload/backend restart. Extend architecture view and result display to reflect the actual tools, calls and checkpoints. Never perform real transactions.

**Acceptance:** eligible and ineligible/read-only paths differ with input; actual MCP tool call returns data; an eligible action pauses and can be reopened and approved/rejected; no duplicated simulated refund/cancellation after repeated submission or resume; visitors cannot access each other's pending actions. UI shows the recorded transaction as fictional and relevant architecture activity.

**Focused validation:** real MCP integration in local environment, one approval/resume from persisted checkpoint (including restart), one rejection/ineligible case and duplicate action/ownership protection. Use existing engine checks selectively. No external payment or AI calls.

**Deliverable:** first complete interactive workflow in Simulation Mode with reusable HITL mechanics and real MCP.

#### Task 2.2 — Product Launch Analyzer

**Objective:** demonstrate actual parallel LangGraph branches, state reduction and deterministic analytics.

**Scope:** implement SPEC §4.2 with small bundled fictional datasets, editable assumptions and three independent specialists. Use Pandas for data manipulation and NumPy for meaningful sensitivity analysis; compute indicators in code and have the simulated/real model contract interpret them. Aggregate branches without lost state; add bounded transient retry and controlled partial failure. Instrument actual analytics and concurrent operations. Reuse the workspace and add a compact chart/metrics/recommendation result component.

**Acceptance:** branches execute concurrently (observed overlapping activity rather than artificial sleeps); parameter changes affect actual calculations; successful branch results survive a recoverable failure and any missing result is identified; chart values derive from returned structured results; no external market data or paid AI calls.

**Focused validation:** deterministic calculation checks, one concurrent run and one representative partial failure/recovery case; browser smoke for the new result. No broad statistical evaluation.

**Deliverable:** second complete scenario. **Internal MVP checkpoint:** both workflows runnable in the shared UI; no independent audit or release process.

### M3 — Workflow catalogue

#### Task 3.1 — Quality Review Agent

**Objective:** demonstrate feedback-driven generation, evaluation and bounded revision.

**Scope:** implement SPEC §4.3 with 3–5 presets, editable supported inputs, threshold and iteration cap. Define typed specification, rubric/feedback, deterministic validation and conditional revision nodes. Simulation derives behavior from current state and feedback rather than replaying fixed events. Add result version selector, rubric, issues, score history and explicit stop reason; preserve actual scores even if they decrease.

**Acceptance:** revision uses actual feedback; different limits/thresholds lead to appropriate termination; accepted and not-accepted/limited results are distinguishable; no fabricated improvement or guarantee of correctness; loops are observable in the shared views.

**Focused validation:** one revision and successful/limited termination pair; basic result UI smoke. No exhaustive evaluation corpus or paid judging.

**Deliverable:** third complete scenario in Simulation, compatible with the shared model adapter contract.

#### Task 3.2 — Intelligent Project Planner

**Objective:** demonstrate genuinely state-dependent supervisor delegation, rather than a fixed sequence.

**Scope:** implement SPEC §4.4 with typed supervisor actions, three allowed specialists, editable goal/budget/duration/team, deterministic cost/capacity/dependency checks, bounded repeated delegation and clear feasibility results. Simulation makes state-dependent selections; Live will use the same graph with model decisions. Add plan/roadmap visualization and delegation history. Reuse events and workspace.

**Acceptance:** at least two meaningful input variants produce different delegation/revision paths or feasibility outcomes; impossible constraints cannot be labeled feasible; loops terminate; actual selected specialists and resulting plan appear in graph, trace and result.

**Focused validation:** two representative input paths including an infeasible or bounded-stop case; small check of deterministic feasibility rules and browser result smoke.

**Deliverable:** fourth complete scenario in Simulation. All required graph contracts and result components are now available for Live integration.

### M4 — Restricted Live

#### Task 4.1 — Budget Guard and real-model adapter (disabled by default)

**Objective:** add a safe paid execution path without enabling spending.

**Scope:** implement SPEC §§7–8 grant policy and persistence, atomic reservation and run-count accounting, per-attempt authorization/price/token bounds, usage reconciliation, safe terminal/paused reservation behavior, month rollover, unknown charges and global disable/revoke/expiry checks. Use exact monetary arithmetic, verified configurable price table and allowlisted model IDs. Integrate OpenAI through the common model adapter and the same four graphs; bound retries and output/reasoning tokens. Do not call a real API during implementation; verify model capabilities/configuration against current official docs and use test doubles for provider behavior. Live remains inaccessible to public sessions until Telegram flow and explicit operator enablement.

**Acceptance:** a valid test grant permits the mocked provider path and produces structured decisions for the same graph contracts; no call without a valid grant, live enablement and sufficient reservation; concurrent admissions cannot oversubscribe global/individual limits; expired/revoked/disabled grants stop new attempts; paused resume does not double-count the run; ambiguous charges remain conservatively accounted; Simulation never invokes the paid adapter. No public activation or paid validation in this task.

**Focused validation:** use PostgreSQL transactions to check a small concurrent reservation case, policy denial, reconciliation/unknown outcome and a pause/month-boundary case where relevant; mock provider usage/tool responses. Prefer one parameterized test to redundant suites. These are financial safeguards, not a formal audit.

**Deliverable:** guarded Live capability, usage accounting and grant policy, with production Live off and no provider charges incurred.

#### Task 4.2 — Telegram access and owner controls

**Objective:** allow a recruiter to request access and the owner to approve or reject directly on a phone.

**Scope:** implement SPEC §7: modal with name, company and optional LinkedIn, request persistence/validation, immediate notification attempt, authenticated webhook, idempotent approval/rejection, 24-hour session-bound grants with both configurable limits, status polling and display. Implement the agreed small owner controls for status/usage, pending requests, active grants, revocation and global enable/disable. Keep access-request PII out of run events; apply request cooldown/rate limits. Use HTTPX and a local fake notifier. Do not add a web admin panel or require a recruiter's Telegram account.

**Acceptance:** fake Telegram notification has correct fields and buttons; authenticated callback approves/rejects exactly once; only requesting session gains access; UI shows remaining allowance, expiry and relevant denied/revoked states; unauthorized owner actions fail; disable/revoke stops new paid calls through the shared guard. Failure to deliver is shown honestly. No real Telegram credentials or messages are needed for local checks.

**Focused validation:** end-to-end local request → mocked notification → authenticated callback → visitor status, plus invalid callback/duplicate/other-session denial and revocation. Test commands using the same policy functions; no exhaustive bot interaction matrix.

**Deliverable:** completed access flow and owner operations, with Live disabled until deployment and separate authorization.

### M5 — Portfolio experience

#### Task 5.1 — Visual polish, complete localization and release candidate

**Objective:** make the required four-scenario application attractive, intuitive and ready to show recruiters.

**Scope:** finish SPEC §2: distinctive animated homepage and cards, ready-to-run presets, coherent result panels, actual per-scenario architecture diagrams and contextual explanations/source links, responsive workspace, visible mode/limits and usable timeline/inspector. Complete EN/IT/PT-BR across public pages, presets, validation/status/results and simulation output, keeping technical IDs English. Verify locale captured per run; changing locale does not regenerate outputs. Complete light/dark/system themes, the responsive SVG flag selector (SPEC §2.3), reduced motion and keyboard basics. Finish Architecture/About/Privacy pages and recent-run reopen experience. Implement bounded retention/cleanup (including checkpoints and access-request data) per SPEC §6.3, preserving accounting and active runs. Set sensible retention and resource defaults; document them. Complete English README with setup, real versus simulated behavior, technical patterns, architecture, access flow, deployment configuration and known limits.

**Acceptance:** all four workflows start easily without registration, with editable examples and meaningful results; both visual perspectives and Inspector/Trace display actual events; all three languages and two themes work consistently; mobile layout and approval controls remain usable; recent own runs can reopen; retention does not destroy active runs or restore spend/permissions. No placeholder links or misleading labels. Required scope is complete locally.

**Focused validation:** short manual walkthrough of the four scenarios, representative locale/theme/mobile checks, one retention test covering active/accounting protection, and small essential browser smoke (Playwright if useful). Run normal local lint/typecheck/build and directly affected tests. Do not open a broad visual audit or test every permutation.

**Deliverable:** polished local release candidate and useful public README. Optional Replay, Guided Demo, trace export and comparisons are not prerequisites.

### M6 — Release

#### Task 6.1 — Deployment and hosted Simulation smoke

**Objective:** publish the working portfolio without creating unapproved recurring costs or enabling paid execution.

**Scope:** confirm current official hosting quotas, pricing, terms, available domains and project capacity before provisioning. Choose an owner-approved free PostgreSQL provider (Supabase or Neon), Vercel and Render plan; use legitimate additional resources only if terms permit. Configure environment variables, migrations, isolated fictional seeds, one backend worker, bounded pools/MCP lifecycle, CORS/cookies, HTTPS and DNS for `agentflow.ruyguerra.dev` and proposed `api.agentflow.ruyguerra.dev` (or agreed equivalent). Configure Telegram bot/webhook only with owner-provided setup/permission. Do not put secrets in messages, source files or logs. Record actual hosted startup behavior and approximate memory in representative runs; do not perform load certification. Keep Live globally off. Document actual URLs, environment/setup, plan limitations and any manual owner steps.

**Acceptance:** canonical public URL loads; hosted Simulation can execute the four scenarios with real events/persistence; SSE reconnect and same-session HITL work in a representative hosted run; Telegram notification/decision works if credentials and explicit permission are provided; no secrets are exposed; no paid API calls and no unapproved paid plans. If DNS/credentials/quota/hosting access are unavailable, leave the affected portion explicitly pending rather than claiming release readiness.

**Focused validation:** one brief hosted walkthrough across four scenarios, with one representative reconnect and one real Telegram approval/rejection flow where authorized; simple resource observation and health check. Reuse previous results for unaffected features.

Signed-out GitHub source-link verification is deferred to Task 6.2 after the owner publishes the intentionally private repository. Existing source links stay in place.

**Deliverable:** hosted Simulation release candidate, deployment configuration and actual URLs; concise handoff for any owner actions. Do not substitute screenshots or local tests for missing hosted evidence.

#### Task 6.2 — Authorized Live validation and release closure

**Objective:** verify the actual paid-model behavior with a small, explicitly approved validation budget and finish the portfolio release.

**Scope:** before any real call, verify current model identifiers, prices, tool/structured-output support, token accounting and guard configuration; obtain explicit owner approval for provider, validation budget and environment. Use a valid session grant, then run one representative Live example for each workflow, selecting examples that exercise its main pattern. Use additional paid attempts only if necessary to resolve an observed blocker and still within the authorization; ask before increasing the budget. Record actual provider usage/cost and important limitations. Check that the real-model architecture events and simulation/live distinctions are accurate. Verify deployed public navigation and concise README links, update task statuses and known limitations, and leave the global Live switch in the state explicitly requested by the owner (otherwise off).

**Acceptance:** four representative real-model runs demonstrate their intended pattern with valid structured outputs or actual tool/routing behavior; spending and authorization operate as specified; hosted Simulation remains accessible; canonical site and public source/documentation are coherent. Do not claim a workflow is validated if only its mocked model was exercised. Without paid validation permission, report the release as pending this task; local/hosted free functionality can still be described accurately.

**Focused validation:** the four authorized workflow executions above (each may contain several model calls) and only necessary targeted regression checks. No paid benchmarks, broad LLM quality corpus, repeated audit, or ceremonial final full-suite rerun. One concise release summary is sufficient.

**Deliverable:** accepted portfolio release or explicit list of remaining actual blockers, not a new backlog of optional improvements.

## 4. Optional enhancements — not release blockers

Consider only after the owner accepts the required scope. If free hosting cold starts materially affect the experience, Replay of sanitized genuine Live recordings may be the highest-value follow-up. Guided Demo, downloadable JSON trace and execution comparison can be considered individually. Implement only on explicit request; do not add a milestone or test requirement for an omitted optional feature. Do not invent recorded AI events. See SPEC §§1, 3 and 11.

## 5. Operating procedure for each task

1. Owner starts a fresh Codex session and identifies exactly one task. Codex reads `AGENTS.md`, `SPEC.md`, this plan and relevant existing code/status. Inspect the worktree and note unrelated changes before editing.
2. Implement the smallest complete change satisfying that task. Keep Simulation functional and paid execution disabled unless explicitly authorized. Stop for a real destructive action, spending decision, credential/DNS/production action, or material scope conflict requiring owner input; resolve ordinary implementation details locally.
3. Run focused checks from the task. Reuse previous acceptance evidence when unaffected. Report actual commands, results, material limitations and any blocker. Do not claim tests ran unless they did.
4. Update this plan's task status accurately (`Not started`, `In progress`, `Ready for review`, `Complete`, `Blocked`). `Complete` means owner acceptance or acceptance explicitly delegated by the owner; otherwise use `Ready for review`. No separate verification session by default. If a blocker remains, describe it briefly and continue only unaffected authorized scope.
5. Create one coherent commit when instructed; push only when authorized. Preserve unrelated work and never reset, force-push or rewrite history without explicit authorization. Stop and provide the summary for the next fresh session.

The status table is the only ongoing task tracker. A short note beside a status may record the relevant commit or blocker; avoid accumulating transcripts or creating additional status/audit files. If the owner accepts a task after its implementation session, update its status in the next authorized session or as explicitly requested.

## 6. Release decision

Use SPEC §10 as the release checklist, established incrementally by the task outcomes. Review remaining blockers once, not as a separate audit campaign. No optional feature, speculative optimization or arbitrary code-coverage target can block completion. Actual hosted operation and authorized representative Live validation are required for claiming the full portfolio release complete. Any paid validation not authorized remains explicitly pending. The owner decides when to publish and whether to keep Live enabled.
