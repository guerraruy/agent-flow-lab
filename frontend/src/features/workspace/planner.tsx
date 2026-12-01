import { ArrowDownLeft, ArrowUpRight, CheckCircle2, CircleAlert, CornerUpLeft, Milestone } from "lucide-react";

import type { Copy, Locale } from "../../lib/catalogue";
import type { ExecutionEvent } from "../../lib/execution-event";
import { plannerFields, type JsonObject, type PlannerWorkflow, type Run } from "./api";
import type { Selection } from "./observations";

export const specialists = ["technical_specialist", "resource_specialist", "schedule_specialist"] as const;
type Specialist = typeof specialists[number];
type PlannerCopy = Copy["projectPlanner"];
type Label = keyof PlannerCopy;
type Action = "delegate" | "revise" | "return";

function label(copy: PlannerCopy, code: unknown) {
  return typeof code === "string" && Object.hasOwn(copy, code) ? copy[code as Label] : undefined;
}

export function PlannerInputs({ workflow, input, setInput, copy, locale }: {
  workflow: PlannerWorkflow; input: JsonObject; setInput: (input: JsonObject) => void; copy: Copy; locale: Locale;
}) {
  const limits = workflow.input_schema.properties;
  const text = copy.projectPlanner;
  return <>
    <label>{text.objective}
      <select value={String(input.objective)} aria-describedby="planner-objective-help"
        onChange={(event) => setInput({ ...input, objective: event.target.value })}>
        {limits.objective.enum.map((key) => <option key={key} value={key}>
          {workflow.presets.find(({ input }) => input.objective === key)?.label[locale] ?? key}
        </option>)}
      </select>
      <small id="planner-objective-help">{text.objectiveHelp}</small>
    </label>
    {plannerFields.map((field) => <label key={field}>{text[field]}
      <input type="number" required min={limits[field].minimum} max={limits[field].maximum}
        value={typeof input[field] === "number" ? input[field] : ""}
        onChange={(event) => setInput({ ...input, [field]: event.target.value === "" ? null : event.target.valueAsNumber })} />
    </label>)}
  </>;
}

export function plannerRoute(event: ExecutionEvent): { specialist: Specialist; action: Action; number: number } | null {
  if (event.type !== "route.selected" || typeof event.data.number !== "number") return null;
  const action = event.data.action;
  if (action !== "delegate" && action !== "revise" && action !== "return") return null;
  const specialist = specialists.find((id) => id === (action === "return" ? event.data.source : event.data.target));
  return specialist ? { specialist, action, number: event.data.number } : null;
}

export function plannerRequest(event: ExecutionEvent) {
  const route = plannerRoute(event);
  return route !== null && route.action !== "return";
}

export function plannerRouteText(event: ExecutionEvent, copy: Copy, locale: Locale) {
  const text = copy.projectPlanner;
  if (event.type === "route.selected" && event.node_id === "supervisor" && event.data.target === "finish_plan") {
    const reason = event.data.stop_reason;
    return { heading: text.finish_plan, detail: typeof reason === "string" ? label(text, stopLabels[reason] ?? reason) : undefined };
  }
  const route = plannerRoute(event);
  if (!route) return null;
  return {
    heading: `#${route.number.toLocaleString(locale)} · ${text[route.action]} · ${text[route.specialist]}`,
    detail: label(text, route.action === "return" ? event.data.finding : event.data.reason),
  };
}

export function PlannerProgress({ events, copy, locale, select }: {
  events: ExecutionEvent[]; copy: Copy; locale: Locale; select: (selection: Selection) => void;
}) {
  const request = events.findLast(plannerRequest);
  const finalRoute = events.findLast((event) => event.type === "route.selected" && event.node_id === "supervisor"
    && event.data.target === "finish_plan");
  if (finalRoute) {
    const finish = plannerRouteText(finalRoute, copy, locale);
    return <div className="planner-progress">
      {finalRoute.data.stop_reason === "plan_ready"
        ? <CheckCircle2 size={19} aria-hidden="true" /> : <CircleAlert size={19} aria-hidden="true" />}
      <div aria-live="polite"><strong>{finish?.heading}</strong><p>{finish?.detail}</p></div>
      <button className="inline-link" onClick={() => select({ kind: "event", sequence: finalRoute.sequence })}>{copy.inspector}</button>
    </div>;
  }
  const recent = events.findLast((event) => plannerRoute(event) !== null);
  if (!request || !recent) return null;
  const turn = plannerRouteText(request, copy, locale);
  const route = plannerRoute(recent);
  if (!turn || !route) return null;
  const text = copy.projectPlanner;
  const response = route.action === "return" ? label(text, recent.data.finding) : null;
  const Icon = response ? ArrowDownLeft : route.action === "revise" ? CornerUpLeft : ArrowUpRight;
  return <div className="planner-progress" data-action={route.action}>
    <Icon size={19} aria-hidden="true" />
    <div aria-live="polite">
      <strong>{turn.heading}</strong>
      <p>{turn.detail}</p>
      {response && <small>{text.return} · {response}</small>}
    </div>
    <button className="inline-link" onClick={() => select({ kind: "event", sequence: recent.sequence })}>{copy.inspector}</button>
  </div>;
}

interface ProjectPlan {
  project: { budget_eur: number; deadline_days: number; team_size: number };
  findings: {
    technical: { scope: "full_scope" | "core_scope" } | null;
    resource: { assigned_people: number; procurement: "standard_tools" | "shared_tools" } | null;
    schedule: { strategy: "serial_work" | "parallel_work" } | null;
  };
  assessment: {
    issues: Label[];
    budget: { labor_eur: number; tools_eur: number; total_eur: number; daily_rate_eur: number; person_days: number } | null;
    roadmap: { id: Label; dependencies: Label[]; start_day: number; end_day: number; people: number }[];
    duration_days: number | null;
    peak_people: number | null;
    capacity_person_days: number | null;
    excluded: Label[];
  } | null;
  feasibility: "feasible" | "infeasible" | "partial";
  stop_reason: string;
  history: {
    number: number;
    request: { specialist: Specialist; reason: Label; action: Exclude<Action, "return"> };
    finding: Label;
    assigned_people: number | null;
    issues: Label[];
  }[];
}

const stopLabels: Record<string, Label> = {
  plan_ready: "constraints_met",
  unresolved_constraints: "constraints_unresolved",
  incomplete_findings: "findings_missing",
};

function Roadmap({ assessment, deadline, text, locale }: {
  assessment: NonNullable<ProjectPlan["assessment"]>; deadline: number; text: PlannerCopy; locale: Locale;
}) {
  const { duration_days, roadmap } = assessment;
  if (duration_days === null) return null;
  const span = Math.max(duration_days, deadline);
  const onTime = deadline >= duration_days;
  const position = (day: number) => `${day / span * 100}%`;
  const format = (day: number) => day.toLocaleString(locale);
  const deadlineLabel = `${text.deadline} · ${text.workingDay} ${format(deadline)}`;
  return <section className="planner-card planner-roadmap">
    <div className="planner-card-heading">
      <h4><Milestone size={17} />{text.roadmap}</h4>
      <span>{deadlineLabel}</span>
    </div>
    <div className="planner-roadmap-scale" aria-hidden="true">
      <span>{text.workingDay} {format(1)}</span><span>{text.workingDay} {format(span)}</span>
    </div>
    <ol>
      {roadmap.map((row) => <li key={row.id}>
        <div><strong>{text[row.id]}</strong>
          <small>{text.workingDay} {format(row.start_day)}–{format(row.end_day)} · {text.people} {format(row.people)}</small>
          {row.dependencies.length > 0 && <small>{text.dependsOn} {row.dependencies.map((id) => text[id]).join(", ")}</small>}
        </div>
        <div className="planner-track" aria-hidden="true">
          <span className="planner-bar" style={{ left: position(row.start_day - 1), width: position(row.end_day - row.start_day + 1) }} />
          <span className="planner-deadline" data-on-time={onTime} style={{ left: position(deadline) }} />
        </div>
      </li>)}
    </ol>
  </section>;
}

export function PlannerResults({ run, title, copy, locale, events, select }: {
  run: Run; title?: string; copy: Copy; locale: Locale; events: ExecutionEvent[]; select: (selection: Selection) => void;
}) {
  const result = run.result as unknown as ProjectPlan;
  const { project, assessment, findings, history, feasibility, stop_reason } = result;
  const text = copy.projectPlanner;
  const executionReason = run.reason && Object.hasOwn(copy.qualityExecutionReasons, run.reason)
    ? copy.qualityExecutionReasons[run.reason as keyof Copy["qualityExecutionReasons"]] : undefined;
  const stop = executionReason ?? label(text, stopLabels[stop_reason] ?? stop_reason);
  const currency = new Intl.NumberFormat(locale, { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
  const number = (value: number | null | undefined) => value?.toLocaleString(locale) ?? "—";
  const euro = (value: number) => currency.format(value);
  const budget = assessment?.budget;
  const Icon = feasibility === "feasible" ? CheckCircle2 : CircleAlert;
  const facts = [
    { name: text.estimatedCost, value: budget ? euro(budget.total_eur) : "—", limit: euro(project.budget_eur), bad: assessment?.issues.includes("over_budget") },
    { name: text.estimatedDays, value: number(assessment?.duration_days), limit: number(project.deadline_days), bad: assessment?.issues.includes("past_deadline") },
    { name: text.peak, value: number(assessment?.peak_people), limit: number(Math.min(project.team_size, findings.resource?.assigned_people ?? project.team_size)), bad: assessment?.issues.includes("over_capacity") },
  ];
  return <div className="planner-results">
    <div className="planner-outcome" data-feasibility={feasibility}>
      <Icon size={24} aria-hidden="true" />
      <div>
        {title && <h4>{title}</h4>}
        <strong>{text[feasibility]}</strong>
        <p>{stop}</p>
        {!!assessment?.issues.length && <ul>{assessment.issues.map((issue) => <li key={issue}>{text[issue]}</li>)}</ul>}
      </div>
    </div>
    <dl className="planner-facts">
      {facts.map(({ name, value, limit, bad }) => <div key={name}>
        <dt>{name}</dt><dd data-over={bad}>{value} <small>/ {limit}</small></dd>
      </div>)}
    </dl>
    {assessment && <Roadmap assessment={assessment} deadline={project.deadline_days} text={text} locale={locale} />}
    {!!assessment?.excluded.length && <p className="planner-deferred">
      <strong>{text.deferred}</strong> · {assessment.excluded.map((id) => text[id]).join(", ")}
    </p>}
    <div className="planner-breakdown">
      {budget && <section className="planner-card"><h4>{text.costBreakdown}</h4>
        <dl className="planner-lines">
          <div><dt>{text.labor}</dt><dd>{euro(budget.labor_eur)}</dd></div>
          <div><dt>{text.tools} · {findings.resource && text[findings.resource.procurement]}</dt><dd>{euro(budget.tools_eur)}</dd></div>
          <div><dt>{text.dailyRate}</dt><dd>{euro(budget.daily_rate_eur)}</dd></div>
        </dl>
      </section>}
      {findings.resource && <section className="planner-card"><h4>{text.allocation}</h4>
        <dl className="planner-lines">
          <div><dt>{text.assigned}</dt><dd>{number(findings.resource.assigned_people)} / {number(project.team_size)}</dd></div>
          <div><dt>{text.effort}</dt><dd>{number(budget?.person_days)}</dd></div>
          <div><dt>{text.capacity}</dt><dd>{number(assessment?.capacity_person_days)}</dd></div>
        </dl>
      </section>}
    </div>
    <p className="muted">{text.assumptions}</p>
    {history.length > 0 && <section className="planner-card planner-history"><h4>{text.history}</h4>
      <ol>{history.map((entry, index) => {
        const { specialist, reason, action } = entry.request;
        const previous = history.slice(0, index).findLast((other) => other.request.specialist === specialist);
        const decision = events.find((event) => plannerRequest(event) && event.data.number === entry.number);
        const finding = `${text[entry.finding]}${entry.assigned_people === null ? "" : ` · ${text.people} ${number(entry.assigned_people)}`}`;
        return <li key={entry.number} data-revision={action === "revise"}>
          <span className="planner-turn">{number(entry.number)}</span>
          <div><strong>{text[specialist]} · {text[action]}</strong><p>{text[reason]}</p>
            <small>{previous && text[previous.finding] !== text[entry.finding] && `${text[previous.finding]} → `}{finding}</small>
            {!!entry.issues.length && <p>{entry.issues.map((issue) => text[issue]).join(" ")}</p>}
          </div>
          {decision && <button className="inline-link" onClick={() => select({ kind: "event", sequence: decision.sequence })}>{copy.inspector}</button>}
        </li>;
      })}</ol>
    </section>}
  </div>;
}
