import { ArrowUpRight, ChevronDown, ChevronUp, ListTree, ScanLine } from "lucide-react";

import { languageNames, launchId, plannerId, qualityId, source, type Copy, type Locale, type WorkflowId } from "../../lib/catalogue";
import type { ExecutionEvent } from "../../lib/execution-event";
import type { Run } from "./api";
import { selectionDetails } from "./flow";
import type { Observations, Selection } from "./observations";
import { QualityResults, reviewRoute } from "./quality";
import { PlannerResults, plannerRequest, plannerRouteText } from "./planner";
import { LaunchAnalysis } from "./launch";
import { SupportFacts } from "./support";

export function timeLabel(timestamp: string, locale: Locale) {
  return new Intl.DateTimeFormat(locale, {
    hour: "2-digit", minute: "2-digit", second: "2-digit", fractionalSecondDigits: 3,
  }).format(new Date(timestamp));
}

function measure(value: number, locale: Locale) {
  return new Intl.NumberFormat(locale, { style: "unit", unit: "millisecond", maximumFractionDigits: 3 }).format(value);
}

export function Inspector({ workflowId, copy, locale, events, selection, open, onToggle, select }: {
  workflowId: WorkflowId; copy: Copy; locale: Locale; events: ExecutionEvent[]; selection: Selection | null;
  open: boolean; onToggle: () => void; select: (selection: Selection) => void;
}) {
  const selectedEvent = selection?.kind === "event" ? events.find((event) => event.sequence === selection.sequence) : undefined;
  const context = selection && selectionDetails(selection, copy, workflowId);
  const eventContext = selectedEvent && selectionDetails(
    selectedEvent.node_id && selectedEvent.component === "langgraph"
      ? { kind: "node", id: selectedEvent.node_id }
      : { kind: "component", id: selectedEvent.component },
    copy, workflowId,
  );
  const details = selectedEvent?.type === "checkpoint.saved"
    ? { label: copy.checkpoints, detail: copy.checkpointHelp, url: `${source}/backend/app/engine/observation.py` }
    : selectedEvent?.type === "workflow.interrupted" || selectedEvent?.type === "workflow.resumed"
      ? { label: copy.whyApproval, detail: copy.await_approvalHelp, url: `${source}/backend/app/persistence/executions.py` }
      : context ?? eventContext;
  const matching = events.filter((event) => {
    if (!selection) return false;
    switch (selection.kind) {
      case "component": return selection.id === "browser" || event.component === selection.id;
      case "node": return event.node_id === selection.id || (plannerRequest(event) && event.data.target === selection.id);
      case "event": return event === selectedEvent || (!!selectedEvent?.operation_id && event.operation_id === selectedEvent.operation_id);
    }
  }).reverse();

  return (
    <aside className={`lab-panel inspector ${!selection ? "empty-selection" : ""}`}>
      <button className="panel-toggle" onClick={onToggle} aria-expanded={open} aria-controls="inspector">
        <ScanLine size={17} /><span>{copy.inspector}</span>{open ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
      </button>
      {open && <div className="panel-body inspector-body" id="inspector">
        {!selection && <p className="muted">{copy.inspectorHelp}</p>}
        {details && <div className="inspector-context">
          <h3>{details.label}</h3>
          <strong>{copy.why}</strong><p>{details.detail}</p>
          <a href={details.url}>{copy.source}<ArrowUpRight size={13} /></a>
        </div>}
        {selection && !matching.length && <p className="muted">{copy.noObservations}</p>}
        {matching.map((event) => (
          <details className="event-details" key={event.sequence} open={selectedEvent === event || undefined}>
            <summary><span>#{event.sequence} · {event.type}</span>
              <small>{event.duration_ms === null ? timeLabel(event.timestamp, locale) : measure(event.duration_ms, locale)}</small>
            </summary>
            <dl className="event-fields">
              <dt>component</dt><dd>{event.component}</dd>
              <dt>timestamp</dt><dd><time dateTime={event.timestamp}>{event.timestamp}</time></dd>
              {event.status && <><dt>status</dt><dd>{copy[event.status]}</dd></>}
              {event.duration_ms !== null && <><dt>duration_ms</dt><dd>{measure(event.duration_ms, locale)}</dd></>}
              {event.node_id && <><dt>node_id</dt><dd><button className="inline-link" onClick={() => select({ kind: "node", id: event.node_id! })}>{event.node_id}</button></dd></>}
              {event.operation_id && <><dt>operation_id</dt><dd>{event.operation_id}</dd></>}
              {event.parent_operation_id && <><dt>parent_operation_id</dt><dd>{event.parent_operation_id}</dd></>}
            </dl>
            {reviewRoute(event) && <p className="review-trace-note">
              {copy.qualityIteration} {String(event.data.iteration)} · {copy.qualityLatestScore} {String(event.data.score)} / 100
            </p>}
            {plannerRouteText(event, copy, locale) && <p className="review-trace-note">
              {plannerRouteText(event, copy, locale)?.heading} · {plannerRouteText(event, copy, locale)?.detail}
            </p>}
            {event.type === "retry.scheduled" && event.component === "python_tools" && <p className="retry-note">{copy.riskRetryNote}</p>}
            <pre>{JSON.stringify(event.data, null, 2)}</pre>
          </details>
        ))}
      </div>}
    </aside>
  );
}

export function Trace({ copy, locale, events, selection, select }: {
  copy: Copy; locale: Locale; events: ExecutionEvent[]; selection: Selection | null; select: (selection: Selection) => void;
}) {
  if (!events.length) return <div className="empty-trace"><ListTree size={26} /><p>{copy.noEvents}</p></div>;
  return <ol className="trace">
    {events.map((event) => <li key={event.sequence}>
      <button className="trace-row" data-retry={event.type === "retry.scheduled"} aria-pressed={selection?.kind === "event" && selection.sequence === event.sequence}
        onClick={() => select({ kind: "event", sequence: event.sequence })}>
        <span className="trace-seq">#{event.sequence}</span>
        <span><strong>{event.type === "retry.scheduled" ? copy.retryScheduled : event.type}</strong><small>{event.component}{event.node_id ? ` / ${event.node_id}` : ""}
          {reviewRoute(event) && ` · ${copy.qualityIteration} ${event.data.iteration} · ${event.data.score}/100`}
          </small>{plannerRouteText(event, copy, locale) && <small className="planner-trace">
            {plannerRouteText(event, copy, locale)?.heading} · {plannerRouteText(event, copy, locale)?.detail}
          </small>}</span>
        <time dateTime={event.timestamp}>{timeLabel(event.timestamp, locale)}</time>
        <span className="trace-duration">{event.duration_ms === null ? "—" : measure(event.duration_ms, locale)}</span>
      </button>
    </li>)}
  </ol>;
}

const outcomes = ["processing", "shipped", "delivered", "order_not_found", "unsupported", "shipment_pending", "shipment_missing", "shipment_unavailable", "ineligible", "rejected", "recorded"] as const;
const reasons = ["execution_failed", "execution_timeout", "backend_interrupted"] as const;

export function Overview({ workflowId, plannerTitle, copy, locale, run, events, observations, select }: {
  workflowId: WorkflowId; copy: Copy; locale: Locale; run: Run | null; events: ExecutionEvent[];
  plannerTitle?: string; observations: Observations; select: (selection: Selection) => void;
}) {
  const launch = workflowId === launchId;
  const quality = workflowId === qualityId;
  const planner = workflowId === plannerId;
  const end = observations.end;
  const timestampMs = (timestamp: string) => Date.parse(timestamp)
    + Number(`0.${timestamp.match(/\.\d{3}(\d+)/)?.[1] ?? "0"}`);
  const original = events.length ? timestampMs(events[0].timestamp) : 0;
  const interrupted = events.find((event) => event.type === "workflow.interrupted");
  const continued = events.find((event) => event.type === "workflow.resumed")
    ?? (end?.status === "cancelled" ? end : undefined);
  const pauseStart = interrupted ? timestampMs(interrupted.timestamp) : 0;
  const wait = interrupted && continued ? Math.max(0, timestampMs(continued.timestamp) - pauseStart) : 0;
  const elapsed = (timestamp: string) => {
    const time = timestampMs(timestamp);
    const paused = Math.min(wait, Math.max(0, time - pauseStart));
    return Math.max(0, time - original - paused);
  };
  const marks = events
    .filter((event) => !event.operation_id || !event.type.endsWith(".started") || observations.open.has(event.operation_id))
    .map((event) => {
      const start = event.operation_id ? observations.starts.get(event.operation_id) : undefined;
      const serverStart = event.data.started_at;
      const duration = event.type.startsWith("workflow.") ? 0 : event.duration_ms ?? 0;
      const offset = typeof serverStart === "string" ? elapsed(serverStart)
        : start ? elapsed(start.timestamp) : Math.max(0, elapsed(event.timestamp) - duration);
      return { event, duration, offset };
    });
  const interval = Math.max(0, ...events.map((event) => elapsed(event.timestamp)), ...marks.map(({ offset, duration }) => offset + duration));
  const waitLabel = new Intl.NumberFormat(locale, {
    style: "unit", unit: "second", maximumFractionDigits: 2,
  }).format(wait / 1000);
  const result = end ? run?.result : null;
  const outcome = outcomes.find((candidate) => candidate === result?.outcome);
  const reason = reasons.find((candidate) => candidate === run?.reason);
  const checkpoint = end ?? observations.pause;
  const usd = checkpoint?.data.api_cost_usd;
  const uncertain = checkpoint?.data.uncertain_cost_usd;
  const live = run?.mode === "live";
  const reported = live ? events.filter((event) => event.component === "openai"
    && typeof event.data.total_tokens === "number") : [];
  const tokens = reported.reduce((total, event) => total + Number(event.data.total_tokens), 0);
  const currency = new Intl.NumberFormat(locale, {
    style: "currency", currency: "USD", maximumFractionDigits: 14,
  });

  return (
    <section className={`lab-panel overview${launch || quality || planner ? " expanded-result" : ""}`}>
      <h2>{copy.overview}</h2>
      <dl className="metrics">
        <div><dt>{copy.duration}</dt><dd>{checkpoint?.duration_ms == null ? "—" : measure(checkpoint.duration_ms, locale)}</dd></div>
        <div><dt>{copy.modelCalls}</dt><dd>{events.length ? events.filter((event) => event.type === "model.started").length.toLocaleString(locale) : "—"}</dd></div>
        <div><dt>{copy.toolCalls}</dt><dd>{events.length ? events.filter((event) => event.type === "tool.started").length.toLocaleString(locale) : "—"}</dd></div>
        <div><dt>{planner ? copy.projectPlanner.delegations : quality ? copy.qualityCycles : launch ? copy.retries : copy.mcpCalls}</dt><dd>{events.length
          ? events.filter(planner ? plannerRequest : quality ? reviewRoute : (event) => event.type === (launch ? "retry.scheduled" : "mcp.tool.started")).length.toLocaleString(locale) : "—"}</dd></div>
        <div><dt>{copy.checkpoints}</dt><dd>{events.length ? events.filter((event) => event.type === "checkpoint.saved").length.toLocaleString(locale) : "—"}</dd></div>
        <div><dt>{live ? copy.estimatedApiCost : copy.apiCost}</dt><dd>{typeof usd === "string" ? currency.format(Number(usd)) : "—"}</dd></div>
        {live && reported.length > 0 && <div><dt>{copy.reportedTokens}</dt><dd>{tokens.toLocaleString(locale)}</dd></div>}
        {live && typeof uncertain === "string" && Number(uncertain) > 0 && <div><dt>{copy.uncertainApiCost}</dt><dd>{currency.format(Number(uncertain))}</dd></div>}
      </dl>
      <div className="overview-detail">
        <section className="timeline">
          <h3>{copy.timeline}</h3>
          {marks.length ? <>
            <p className="muted">{copy.timelineHelp}</p>
            {wait > 0 && <p className="timeline-wait"><span className="state-dot" />{copy.approvalWait} <strong>{waitLabel}</strong></p>}
            <div className="timeline-scale"><span>{measure(0, locale)}</span><span>{measure(interval, locale)}</span></div>
            <ol>
              {marks.map(({ event, offset, duration }) => {
                const left = interval ? offset / interval * 100 : 0;
                const span = interval ? duration / interval * 100 : 0;
                const delegation = plannerRouteText(event, copy, locale);
                const descriptor = `#${event.sequence} ${event.type} · ${timeLabel(event.timestamp, locale)}${delegation ? ` · ${delegation.heading}` : ""}`;
                return <li key={event.sequence}>
                  <button className="timeline-row" title={descriptor} aria-label={descriptor}
                    onClick={() => select({ kind: "event", sequence: event.sequence })}>
                    <span>#{event.sequence} {delegation?.heading ?? event.type}{reviewRoute(event) && ` · ${copy.qualityIteration} ${event.data.iteration}`}</span>
                    <i className="timeline-track" aria-hidden="true"><i style={{ left: `${left}%`, width: `${span}%` }} /></i>
                  </button>
                </li>;
              })}
            </ol>
          </> : <p className="muted">{copy.noEvents}</p>}
        </section>
        <section className="result" id="run-result" tabIndex={-1}>
          <div className="result-heading">
            <h3>{copy.result}</h3>
            {result && run && <span className="result-locale" title={copy.outputLanguage} lang={run.locale}>
              {languageNames[run.locale]}
            </span>}
          </div>
          {quality && result && run ? <QualityResults key={run.id} run={run} copy={copy} locale={locale} />
            : planner && result && run ? <PlannerResults run={run} title={plannerTitle} copy={copy} locale={locale} events={events} select={select} />
            : launch && result && run ? <LaunchAnalysis result={result} copy={copy} locale={locale} runLocale={run.locale} />
            : typeof result?.message === "string" ? <>
            {outcome && <span className="result-tag">{copy[outcome]}</span>}
            <p className="result-message" lang={run?.locale}>{result.message}</p>
            <SupportFacts copy={copy} locale={locale} result={result} />
          </> : <p className="muted">{end && run && !["created", "running"].includes(run.status)
            ? reason ? copy[reason] : copy.noOutput : run?.status === "awaiting_approval" ? copy.resultAfterDecision : copy.noResult}</p>}
        </section>
      </div>
    </section>
  );
}
