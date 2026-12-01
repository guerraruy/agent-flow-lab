"use client";

import { Activity, ChevronDown, ChevronUp, GitBranch, ListTree, LockKeyhole, Play, Settings2, Square, Workflow as WorkflowIcon } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import type { Copy, Locale } from "../../lib/catalogue";
import { api, ApiError, running, supportId, type JsonObject, type Run, type Workflow } from "./api";
import { speeds, type Speed } from "./events";
import { Flow } from "./flow";
import { Inspector, Overview, timeLabel, Trace } from "./inspection";
import { observe, type Selection } from "./observations";
import { useExecution } from "./use-execution";

const views = [
  { id: "workflow", icon: WorkflowIcon },
  { id: "liveArchitecture", icon: GitBranch },
  { id: "trace", icon: ListTree },
] as const;
const requestTypes = ["order_status", "delivery_status", "refund"] as const;

function selectInput(input: JsonObject) {
  return {
    order_id: typeof input.order_id === "string" ? input.order_id : "",
    request_type: typeof input.request_type === "string" ? input.request_type : "",
  };
}

export function Workspace({ copy, locale }: { copy: Copy; locale: Locale }) {
  const [workflow, setWorkflow] = useState<Workflow>();
  const [loading, setLoading] = useState<"connecting" | "ready" | "unavailable">("connecting");
  const [reload, setReload] = useState(0);
  const [runs, setRuns] = useState<Run[]>([]);
  const [visited, setVisited] = useState<Run[]>([]);
  const [run, setRun] = useState<Run | null>(null);
  const [input, setInput] = useState<ReturnType<typeof selectInput>>();
  const [presetId, setPresetId] = useState("");
  const [command, setCommand] = useState<"starting" | "cancelling" | null>(null);
  const [error, setError] = useState("");
  const [view, setView] = useState<(typeof views)[number]["id"]>("workflow");
  const [speed, setSpeed] = useState<Speed>("normal");
  const [selection, setSelection] = useState<Selection | null>(null);
  const [configure, setConfigure] = useState(true);
  const [inspect, setInspect] = useState(true);

  const { events, behind, stream, reduced } = useExecution(run?.id, setRun, speed);
  const currentEvents = events[0]?.run_id === run?.id ? events : [];
  const observations = observe(currentEvents);
  const active = running(run);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal };
    const timeout = setTimeout(() => controller.abort("startup_timeout"), 12000);
    async function load() {
      const catalogue = await api<Workflow[]>("/workflows", locale, options);
      const support = catalogue.find(({ id }) => id === supportId);
      if (!support?.presets.length) throw new Error("Missing Support configuration");
      await api("/session", locale, { ...options, method: "POST" });
      const recent = await api<Run[]>("/runs", locale, options);
      setWorkflow(support);
      setPresetId((id) => id || support.presets[0].id);
      setInput((value) => value ?? selectInput(support.presets[0].input));
      setRuns(recent.filter(({ workflow_id }) => workflow_id === support.id));
      setLoading("ready");
    }
    void load().catch(() => {
      if (!controller.signal.aborted || controller.signal.reason === "startup_timeout") setLoading("unavailable");
    }).finally(() => clearTimeout(timeout));
    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [locale, reload]);

  function select(next: Selection) {
    setSelection(next);
    setInspect(true);
  }

  async function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!workflow || !input || command || active) return;
    setError("");
    setCommand("starting");
    try {
      const next = await api<Run>("/runs", locale, {
        method: "POST",
        body: JSON.stringify({ workflow_id: workflow.id, input, mode: "simulation", locale }),
      });
      rememberCurrent();
      setSelection(null);
      setRun(next);
    } catch (error) {
      setError(error instanceof ApiError && error.message ? error.message : copy.requestFailed);
    } finally {
      setCommand(null);
    }
  }

  async function cancel() {
    if (!run || !active || command) return;
    setError("");
    setCommand("cancelling");
    try {
      const updated = await api<Run>(`/runs/${run.id}/cancel`, locale, { method: "POST" });
      setRun((previous) => previous?.id !== updated.id || previous.finished_at ? previous : updated);
    } catch (error) {
      setError(error instanceof ApiError && error.message ? error.message : copy.requestFailed);
    } finally {
      setCommand(null);
    }
  }

  // Keep the loaded history intact and replace snapshots as newer run status arrives.
  const history = [...(run ? [run] : []), ...visited, ...runs]
    .filter((entry, index, entries) => entries.findIndex(({ id }) => id === entry.id) === index)
    .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)).slice(0, 8);

  function rememberCurrent() {
    if (run) setVisited((previous) => [run, ...previous.filter(({ id }) => id !== run.id)].slice(0, 8));
  }

  function switchRun(next: Run) {
    if (run?.id === next.id || active || command) return;
    rememberCurrent();
    setError("");
    setSelection(null);
    setRun(next);
  }

  const status = run ? copy[run.status] : copy.waiting;
  const streamText = stream === "unavailable" ? copy.unavailable
    : stream === "closed" ? behind ? copy.playing : null : copy[stream];
  const retry = () => {
    setLoading("connecting");
    setReload((count) => count + 1);
  };

  return (
    <main className="workspace">
      <div className="workspace-heading">
        <div>
          <div className="eyebrow">{copy.catalogue}</div>
          <h1>{workflow?.title[locale] ?? copy.support}</h1>
          <p>{copy.supportText}</p>
        </div>
        <div className="workspace-mode">
          <div><span className="sim-badge"><span />{copy.simulation}</span>
            <span className="mode-lock"><LockKeyhole size={14} />{copy.live}</span></div>
          <p>{copy.simulationText}</p>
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
            {loading === "ready" && workflow && input && <form className="config-form" onSubmit={start}>
              <label>{copy.preset}
                <select value={presetId} onChange={(event) => {
                  const preset = workflow.presets.find(({ id }) => id === event.target.value);
                  if (preset) {
                    setPresetId(preset.id);
                    setInput(selectInput(preset.input));
                  }
                }}>{workflow.presets.map((preset) => <option key={preset.id} value={preset.id}>{preset.label[locale]}</option>)}</select>
              </label>
              <label>{copy.orderId}
                <input required value={input.order_id} pattern={workflow.input_schema.properties.order_id.pattern}
                  maxLength={workflow.input_schema.properties.order_id.maxLength} aria-describedby="fixture-help"
                  onChange={(event) => setInput({ ...input, order_id: event.target.value.toUpperCase() })} />
                <small id="fixture-help">{copy.fixtureHelp}</small>
              </label>
              <label>{copy.requestType}
                <select value={input.request_type} onChange={(event) => setInput({ ...input, request_type: event.target.value })}>
                  {workflow.input_schema.properties.request_type.enum.map((type) =>
                    <option key={type} value={type}>{requestTypes.includes(type as typeof requestTypes[number]) ? copy[type as typeof requestTypes[number]] : type}</option>)}
                </select>
              </label>
              <button className="button primary run-button" disabled={active || command !== null}>
                <Play size={16} fill="currentColor" />{command === "starting" ? copy.starting : copy.run}
              </button>
            </form>}
            <div className="recent">
              <h3>{copy.recent}</h3>
              {!history.length && loading === "ready" && <p className="muted">{copy.noRuns}</p>}
              {history.length > 0 && <ul>
                {history.map((item) => <li key={item.id}>
                  <button disabled={active || command !== null} aria-pressed={run?.id === item.id} onClick={() => switchRun(item)}>
                    <span>{item.id.slice(0, 8)}</span><small>{copy[item.status]}</small>
                    <time dateTime={item.created_at}>{timeLabel(item.created_at, locale)}</time>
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
            {run && <code title={run.id}>{run.id.slice(0, 8)}</code>}
            {run && streamText && <span role="status" className="muted stream-label"><Activity size={13} />{streamText}</span>}
            {active && <button className="button cancel-button" onClick={cancel} disabled={run?.cancel_requested || command !== null}>
              <Square size={13} />{run?.cancel_requested || command === "cancelling" ? copy.cancelling : copy.cancel}
            </button>}
          </div>
          {error && <p role="alert" className="command-error">{error}</p>}
          {view === "trace" ? <Trace copy={copy} locale={locale} events={currentEvents} selection={selection} select={select} />
            : workflow ? <>
              <Flow key={view} workflow={workflow} architecture={view === "liveArchitecture"} copy={copy}
                events={currentEvents} observations={observations} selection={selection} select={select} />
              <p className="stage-caption">{copy.topologyHelp}</p>
            </> : <div className="empty-trace" role="status">{loading === "unavailable" ? copy.unavailable : copy.connecting}</div>}
        </section>

        <Inspector copy={copy} locale={locale} events={currentEvents} selection={selection} open={inspect}
          onToggle={() => setInspect(!inspect)} select={select} />
        <Overview copy={copy} locale={locale} run={run} events={currentEvents} observations={observations} select={select} />
      </div>
    </main>
  );
}
