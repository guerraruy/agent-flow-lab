"use client";

import { Activity, ArrowDown, ChevronDown, ChevronUp, GitBranch, ListTree, Play, Settings2, Square, Workflow as WorkflowIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { launchId, plannerId, qualityId, scenarioId, scenarioPath, supportId, textLabel, type Copy, type Locale, type WorkflowId } from "../../lib/catalogue";
import { AccessButton, denialText, LiveAccessDialog, useAccess } from "../access/live-access";
import { api, ApiError, running, type ApprovalDecision, type JsonObject, type Run, type Workflow } from "./api";
import { speeds, type Speed } from "./events";
import { LaunchInputs } from "./launch";
import { QualityInputs, QualityProgress } from "./quality";
import { PlannerInputs, PlannerProgress } from "./planner";
import { Flow } from "./flow";
import { Inspector, Overview, Trace } from "./inspection";
import { observe, type Selection } from "./observations";
import { ApprovalPanel } from "./support";
import { useExecution } from "./use-execution";

const views = [
  { id: "workflow", icon: WorkflowIcon },
  { id: "liveArchitecture", icon: GitBranch },
  { id: "trace", icon: ListTree },
] as const;
function optionLabel(value: string, copy: Copy) {
  return textLabel(copy, value) ?? value;
}

function selectInput(input: JsonObject) {
  return {
    order_id: typeof input.order_id === "string" ? input.order_id : "",
    request_type: typeof input.request_type === "string" ? input.request_type : "",
    age_days: typeof input.age_days === "number" ? input.age_days : null,
    shipment_status: typeof input.shipment_status === "string" ? input.shipment_status : null,
    payment_status: typeof input.payment_status === "string" ? input.payment_status : null,
    damage_reason: typeof input.damage_reason === "string" ? input.damage_reason : "damaged",
  };
}

export function Workspace({ copy, locale, id }: { copy: Copy; locale: Locale; id: WorkflowId }) {
  const router = useRouter();
  const [workflow, setWorkflow] = useState<Workflow>();
  const [loading, setLoading] = useState<"connecting" | "ready" | "unavailable">("connecting");
  const [reload, setReload] = useState(0);
  const [mode, setMode] = useState<Run["mode"]>("simulation");
  const access = useAccess(locale, loading === "ready");
  const liveDenial = access.status?.workflow_denials[id];
  const liveReady = !access.failed && liveDenial === null;
  const [runs, setRuns] = useState<Run[]>([]);
  const [visited, setVisited] = useState<Run[]>([]);
  const [run, setRun] = useState<Run | null>(null);
  const loadedRun = useRef(false);
  const [historyCursor, setHistoryCursor] = useState(0);
  const [input, setInput] = useState<JsonObject>();
  const [presetId, setPresetId] = useState("");
  const [command, setCommand] = useState<"starting" | "cancelling" | "deciding" | "opening" | null>(null);
  const [error, setError] = useState("");
  const [view, setView] = useState<(typeof views)[number]["id"]>("workflow");
  const [speed, setSpeed] = useState<Speed>("normal");
  const [selection, setSelection] = useState<Selection | null>(null);
  const [configure, setConfigure] = useState(true);
  const [inspect, setInspect] = useState(true);

  const { events, behind, stream, reduced } = useExecution(run?.id, setRun, speed, historyCursor);
  const currentEvents = events[0]?.run_id === run?.id ? events : [];
  const observations = observe(currentEvents);
  const active = running(run);
  const approval = run?.pending_action;
  const supportInput = input && selectInput(input);
  const launch = id === launchId;
  const quality = id === qualityId;
  const planner = id === plannerId;
  const limitHint = textLabel(copy, run?.reason ?? "");
  const plannerTitle = planner ? workflow?.presets.find((preset) =>
    preset.input.objective === run?.input.objective)?.label[locale] : undefined;

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const timeout = setTimeout(() => controller.abort("startup_timeout"), 12000);
    async function load() {
      const catalogue = await api<Workflow[]>("/workflows", locale, options);
      const scenario = catalogue.find((entry) => entry.id === id);
      if (!scenario?.presets.length) throw new Error("Missing scenario configuration");
      await api("/session", locale, { ...options, method: "POST" });
      const ownRuns = await api<Run[]>(`/runs?workflow_id=${id}`, locale, options);
      if (controller.signal.aborted) return;
      const pendingRun = ownRuns.find(({ status }) => status === "awaiting_approval");
      const preset = scenario.presets.find(({ input }) => input.order_id === pendingRun?.input.order_id
        && input.request_type === pendingRun?.input.request_type) ?? scenario.presets[0];
      setWorkflow(scenario);
      setPresetId((current) => current || preset.id);
      setInput((value) => value ?? pendingRun?.input ?? preset.input);
      setRuns(ownRuns);
      const currentRun = ownRuns.find(running) ?? pendingRun ?? null;
      if (!loadedRun.current) {
        loadedRun.current = true;
        setHistoryCursor(currentRun?.revision ?? 0);
        setRun(currentRun);
      }
      setLoading("ready");
    }
    void load().catch(() => {
      if (!controller.signal.aborted || controller.signal.reason === "startup_timeout") setLoading("unavailable");
    }).finally(() => clearTimeout(timeout));
    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [id, locale, reload]);

  function select(next: Selection) {
    setSelection(next);
    setInspect(true);
  }

  async function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!workflow || !input || command || active || (mode === "live" && !liveReady)) return;
    setError("");
    setCommand("starting");
    try {
      const next = await api<Run>("/runs", locale, {
        method: "POST",
        body: JSON.stringify({ workflow_id: workflow.id, input: workflow.id === supportId ? selectInput(input) : input, mode, locale }),
      });
      rememberCurrent();
      setSelection(null);
      setHistoryCursor(0);
      setRun(next);
    } catch (error) {
      setError(error instanceof ApiError
        ? denialText(copy, error.reason) || textLabel(copy, error.reason ?? "") || error.message || copy.requestFailed
        : copy.requestFailed);
    } finally {
      if (mode === "live") access.refresh();
      setCommand(null);
    }
  }

  async function cancel() {
    if (!run || (!active && !approval) || command) return;
    setError("");
    setCommand("cancelling");
    try {
      const updated = await api<Run>(`/runs/${run.id}/cancel`, locale, { method: "POST" });
      setRun((previous) => previous?.id === updated.id && previous.revision <= updated.revision ? updated : previous);
    } catch (error) {
      setError(error instanceof ApiError && error.message ? error.message : copy.requestFailed);
    } finally {
      setCommand(null);
    }
  }

  async function decide(decision: ApprovalDecision) {
    if (!run || !approval || command) return;
    setCommand("deciding");
    setError("");
    try {
      const updated = await api<Run>(`/runs/${run.id}/resume`, locale, {
        method: "POST",
        body: JSON.stringify({ action_id: approval.id, decision }),
      });
      setRun((previous) => previous?.id === updated.id && previous.revision <= updated.revision ? updated : previous);
    } catch (error) {
      setError(error instanceof ApiError
        ? denialText(copy, error.reason) || textLabel(copy, error.reason ?? "") || error.message || copy.requestFailed
        : copy.requestFailed);
    } finally {
      if (run.mode === "live") access.refresh();
      setCommand(null);
    }
  }

  // Keep the loaded history intact and replace snapshots as newer run status arrives.
  const history = [...(run ? [run] : []), ...visited, ...runs]
    .filter((entry, index, entries) => entries.findIndex(({ id }) => id === entry.id) === index)
    .sort((a, b) => Number(!!b.pending_action) - Number(!!a.pending_action)
      || Date.parse(b.created_at) - Date.parse(a.created_at)).slice(0, 8);

  function rememberCurrent() {
    if (run) setVisited((previous) => [run, ...previous.filter(({ id }) => id !== run.id)].slice(0, 8));
  }

  async function switchRun(next: Run) {
    if (run?.id === next.id || active || command) return;
    setCommand("opening");
    setError("");
    try {
      const current = await api<Run>(`/runs/${next.id}`, locale, { signal: AbortSignal.timeout(10000) });
      rememberCurrent();
      setSelection(null);
      setHistoryCursor(current.revision);
      setRun(current);
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        setRuns((entries) => entries.filter(({ id }) => id !== next.id));
        setVisited((entries) => entries.filter(({ id }) => id !== next.id));
      }
      setError(error instanceof ApiError ? error.message : copy.requestFailed);
    } finally {
      setCommand(null);
    }
  }

  const status = run ? copy[run.status] : copy.waiting;
  const streamText = stream === "unavailable" ? copy.unavailable
    : stream === "closed" || (approval && stream === "receiving") ? behind ? copy.playing : null
    : copy[stream];
  const retry = () => {
    setLoading("connecting");
    setReload((count) => count + 1);
  };

  return (
    <main className="workspace">
      <div className="workspace-heading">
        <div>
          <div className="eyebrow">{copy.catalogue}</div>
          <h1>{workflow?.title[locale] ?? (launch ? copy.launchTitle : quality ? copy.quality : planner ? copy.planner : copy.support)}</h1>
          <p>{launch ? copy.launchText : quality ? copy.qualityText : planner ? copy.plannerText : copy.supportText}</p>
        </div>
        <div className="workspace-mode">
          <div>
            <span className={mode === "simulation" ? "sim-badge" : "mode-lock live-badge"}>
              <span />{mode === "simulation" ? copy.simulation : copy.liveExecution}
            </span>
            <AccessButton access={access} copy={copy} />
          </div>
          <p>{mode === "simulation" ? copy.simulationText : copy.accessLiveHelp}</p>
          {access.status?.state === "approved" && liveDenial && <p role="status">{denialText(copy, liveDenial)}</p>}
          <LiveAccessDialog access={access} copy={copy} locale={locale} workflow={id} />
        </div>
      </div>

      <div className={`workspace-grid ${configure ? "" : "config-closed"} ${inspect ? "" : "inspector-closed"}`}>
        <aside className="lab-panel config">
          <button className="panel-toggle" aria-expanded={configure} aria-controls="configuration"
            onClick={() => setConfigure(!configure)}>
            <Settings2 size={17} /><span>{copy.configuration}</span>{configure ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>
          {configure && <div id="configuration" className="panel-body">
            {loading === "connecting" && <p className="muted" role="status">{copy.connecting}</p>}
            {loading === "unavailable" && <>
              <p className="muted" role="status">{copy.unavailable}</p>
              <button className="button secondary" onClick={retry}>{copy.retry}</button>
            </>}
            {loading === "ready" && workflow && input && <form className="config-form" onSubmit={start}
              onInvalid={(event) => {
                if (event.target instanceof HTMLInputElement) event.target.setCustomValidity(copy.checkInputs);
              }}
              onInput={(event) => {
                if (event.target instanceof HTMLInputElement) event.target.setCustomValidity("");
              }}>
              <label>{copy.scenarioField}
                <select value={id} onChange={(event) => {
                  router.push(scenarioPath(scenarioId(event.target.value)));
                }}>
                  <option value={supportId}>{copy.support}</option>
                  <option value={launchId}>{copy.launchTitle}</option>
                  <option value={qualityId}>{copy.quality}</option>
                  <option value={plannerId}>{copy.planner}</option>
                </select>
              </label>
              <label>{copy.preset}
                <select value={presetId} onChange={(event) => {
                  const preset = workflow.presets.find(({ id }) => id === event.target.value);
                  if (preset) {
                    for (const field of event.currentTarget.form?.querySelectorAll("input") ?? []) {
                      field.setCustomValidity("");
                    }
                    setPresetId(preset.id);
                    setInput(preset.input);
                  }
                }}>{workflow.presets.map((preset) => <option key={preset.id} value={preset.id}>{preset.label[locale]}</option>)}</select>
                <small>{copy.presetHelp}</small>
              </label>
              {workflow.id === launchId ? <LaunchInputs workflow={workflow} input={input} setInput={setInput} copy={copy} />
                : workflow.id === qualityId ? <QualityInputs workflow={workflow} input={input} setInput={setInput} copy={copy} />
                : workflow.id === plannerId ? <PlannerInputs workflow={workflow} input={input} setInput={setInput} copy={copy} locale={locale} />
                : supportInput && <>
                  <label>{copy.orderId}
                    <input required value={supportInput.order_id} pattern={workflow.input_schema.properties.order_id.pattern}
                      maxLength={workflow.input_schema.properties.order_id.maxLength} aria-describedby="fixture-help"
                      onChange={(event) => setInput({ ...supportInput, order_id: event.target.value.toUpperCase() })} />
                    <small id="fixture-help">{copy.fixtureHelp}</small>
                  </label>
                  <label>{copy.requestType}
                    <select value={supportInput.request_type} onChange={(event) => setInput({ ...supportInput, request_type: event.target.value })}>
                      {workflow.input_schema.properties.request_type.enum.map((type) =>
                        <option key={type} value={type}>{optionLabel(type, copy)}</option>)}
                    </select>
                  </label>
                  <details className="fixture-controls">
                    <summary>{copy.demoConditions}</summary>
                    <p className="muted">{copy.demoConditionsHelp}</p>
                    <label>{copy.ageDays}
                      <input type="number" value={supportInput.age_days ?? ""} placeholder={copy.fixtureDefault}
                        min={workflow.input_schema.properties.age_days.anyOf[0].minimum}
                        max={workflow.input_schema.properties.age_days.anyOf[0].maximum}
                        onChange={(event) => setInput({ ...supportInput, age_days: event.target.value === "" ? null : event.target.valueAsNumber })} />
                    </label>
                    {(["shipment_status", "payment_status"] as const).map((field) => <label key={field}>
                      {field === "shipment_status" ? copy.shipmentStatus : copy.paymentStatus}
                      <select value={supportInput[field] ?? ""} onChange={(event) => setInput({ ...supportInput, [field]: event.target.value || null })}>
                        <option value="">{copy.fixtureDefault}</option>
                        {workflow.input_schema.properties[field].anyOf[0].enum.map((value) =>
                          <option key={value} value={value}>{optionLabel(value === "pending" ? "shipment_pending" : value, copy)}</option>)}
                      </select>
                    </label>)}
                    {supportInput.request_type === "refund" && <label>{copy.damageReason}
                      <select value={supportInput.damage_reason} onChange={(event) => setInput({ ...supportInput, damage_reason: event.target.value })}>
                        {workflow.input_schema.properties.damage_reason.enum.map((value) =>
                          <option key={value} value={value}>{optionLabel(value, copy)}</option>)}
                      </select>
                    </label>}
                  </details>
              </>}
              {(access.status?.state === "approved" || mode === "live") && <label>{copy.accessMode}
                <select value={mode} onChange={(event) => setMode(event.target.value === "live" ? "live" : "simulation")}>
                  <option value="simulation">{copy.simulation}</option>
                  <option value="live" disabled={!liveReady}>{copy.liveExecution}</option>
                </select>
              </label>}
              {mode === "live" && !liveReady && <p className="muted" role="status">
                {access.failed ? copy.accessConnection : denialText(copy, liveDenial) || copy.accessGrantRequired}
              </p>}
              <button className="button primary run-button" disabled={active || command !== null || (mode === "live" && !liveReady)}>
                <Play size={16} fill="currentColor" />{command === "starting" ? copy.starting : mode === "live" ? copy.accessRunLive : copy.run}
              </button>
            </form>}
            <div className="recent">
              <h3>{copy.recent}</h3>
              {!history.length && loading === "ready" && <p className="muted">{copy.noRuns}</p>}
              {history.length > 0 && <ul>
                {history.map((item) => <li key={item.id}>
                  <button disabled={active || command !== null} aria-pressed={run?.id === item.id} onClick={() => switchRun(item)}>
                    <span>{item.id.slice(0, 8)}</span><small>{copy[item.status]}</small>
                    <time dateTime={item.created_at}>{new Intl.DateTimeFormat(locale, {
                      dateStyle: "short", timeStyle: "short",
                    }).format(new Date(item.created_at))}</time>
                  </button>
                </li>)}
              </ul>}
            </div>
          </div>}
        </aside>

        <section className="lab-panel stage">
          <div className="stage-toolbar">
            <div className="view-buttons" role="group" aria-label={copy.workflow}>
              {views.map(({ id, icon: Icon }) => <button key={id} aria-pressed={view === id}
                onClick={() => setView(id)}><Icon size={16} /><span>{copy[id]}</span></button>)}
            </div>
            <label className="speed">{copy.speed}
              <select value={reduced ? "immediate" : speed} disabled={reduced} onChange={(event) => setSpeed(event.target.value as Speed)}>
                {(Object.keys(speeds) as Speed[]).map((value) => <option key={value} value={value}>{copy[value]}</option>)}
              </select>
            </label>
          </div>
          <div className="run-line">
            <span className="run-status" data-status={run?.status ?? "waiting"} role="status"><i className="state-dot" />{status}</span>
            {run && <>
              <code title={run.id}>{run.id.slice(0, 8)}</code>
              <span className={run.mode === "live" ? "live-badge" : "muted"}>
                {run.mode === "live" ? copy.liveExecution : copy.simulation}
              </span>
            </>}
            {run && streamText && <span role="status" className="muted stream-label"><Activity size={13} />{streamText}</span>}
            {run?.result && observations.end && <a className="result-jump" href="#run-result">
              {copy.result}<ArrowDown size={13} aria-hidden="true" />
            </a>}
            {(active || approval) && <button className="button cancel-button" onClick={cancel} disabled={run?.cancel_requested || command !== null}>
              <Square size={13} />{run?.cancel_requested || command === "cancelling" ? copy.cancelling : copy.cancel}
            </button>}
          </div>
          {quality && run && <QualityProgress run={run} events={currentEvents} copy={copy} locale={locale} />}
          {planner && <PlannerProgress events={currentEvents} copy={copy} locale={locale} select={select} />}
          {limitHint && <p className="command-error">{limitHint}</p>}
          {error && <p role="alert" className="command-error">{error}</p>}
          {approval && <ApprovalPanel action={approval} copy={copy} locale={locale}
            busy={command !== null} decide={decide} />}
          {view === "trace" ? <Trace copy={copy} locale={locale} events={currentEvents} selection={selection} select={select} />
            : workflow ? <>
              <Flow key={view} workflow={workflow} architecture={view === "liveArchitecture"} copy={copy}
                events={currentEvents} observations={observations} mode={run?.mode ?? mode} selection={selection} select={select} />
              <div className="stage-caption">
                <p>{view === "liveArchitecture" ? copy.architectureLegend : copy.topologyHelp}</p>
                <span className="stage-key"><i aria-hidden="true" />{copy.observedPath}</span>
              </div>
            </> : <div className="empty-trace" role="status">{loading === "unavailable" ? copy.unavailable : copy.connecting}</div>}
        </section>

        <Inspector workflowId={id} copy={copy} locale={locale} events={currentEvents} selection={selection} open={inspect}
          onToggle={() => setInspect(!inspect)} select={select} />
        <Overview workflowId={id} plannerTitle={plannerTitle} copy={copy} locale={locale} run={run} events={currentEvents} observations={observations} select={select} />
      </div>
    </main>
  );
}
