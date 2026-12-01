"use client";

import { CheckCircle2, CircleAlert, FileCheck2, GitCompareArrows } from "lucide-react";
import { useState } from "react";

import type { Copy, Locale } from "../../lib/catalogue";
import type { ExecutionEvent } from "../../lib/execution-event";
import type { JsonObject, QualityWorkflow, Run } from "./api";
import { terminal } from "./events";

const presets = ["password_reset", "order_cancellation", "notification_preferences"] as const;
const rubric = ["coverage", "verifiability", "consistency", "failure_cases", "scope"] as const;
const executionReasons = [
  "execution_timeout", "graph_step_limit", "model_call_limit", "tool_call_limit",
  "event_limit", "visitor_cancelled", "backend_interrupted", "execution_failed",
] as const;

export function QualityInputs({ workflow, input, setInput, copy }: {
  workflow: QualityWorkflow; input: JsonObject; setInput: (input: JsonObject) => void; copy: Copy;
}) {
  const limits = workflow.input_schema.properties;
  const feature = presets.find((preset) => preset === input.feature) ?? presets[0];
  return <>
    <label htmlFor="review-goal">{copy.qualityGoal}
      <textarea id="review-goal" rows={3} maxLength={limits.goal.maxLength}
      value={typeof input.goal === "string" ? input.goal : ""}
      placeholder={copy.qualityPresets[feature].goal} aria-describedby="review-goal-help"
      onChange={(event) => setInput({ ...input, goal: event.target.value })} />
      <small id="review-goal-help" className="muted">{copy.qualityGoalHelp}</small>
    </label>
    <label className="quality-option">
      <input type="checkbox" checked={input.include_optional === true}
        onChange={(event) => setInput({ ...input, include_optional: event.target.checked })} />
      <span>{copy.qualityPresets[feature].optional}</span>
    </label>
    {(["threshold", "max_iterations"] as const).map((field) => <label key={field}>
      {field === "threshold" ? copy.qualityThreshold : copy.qualityMaxIterations}
      <input type="number" required min={limits[field].minimum} max={limits[field].maximum}
        value={typeof input[field] === "number" ? input[field] : ""}
        onChange={(event) => setInput({ ...input, [field]: event.target.value === "" ? null : event.target.valueAsNumber })} />
    </label>)}
  </>;
}

function qualityNumber(value: number, locale: Locale) {
  return new Intl.NumberFormat(locale).format(value);
}

function stopLabel(run: Run, copy: Copy) {
  if (run.result?.stop_reason === "accepted") return copy.qualityAccepted;
  if (run.reason === "iteration_limit") return copy.qualityIterationLimit;
  const reason = executionReasons.find((reason) => reason === run.reason);
  return reason ? copy.qualityExecutionReasons[reason] : null;
}

export function reviewRoute(event: ExecutionEvent) {
  return event.type === "route.selected" && event.node_id === "evaluate_specification"
    && typeof event.data.iteration === "number" && typeof event.data.score === "number";
}

export function QualityProgress({ run, events, copy, locale }: {
  run: Run; events: ExecutionEvent[]; copy: Copy; locale: Locale;
}) {
  const completed = events.findLast(reviewRoute);
  const starts = events.filter((event) => event.type === "node.started" && event.node_id === "generate_specification");
  const stop = events.some(terminal) ? stopLabel(run, copy) : null;
  return <dl className="quality-progress">
    <div><dt>{copy.qualityIteration}</dt><dd>{qualityNumber(starts.length, locale)} / {String(run.input.max_iterations)}</dd></div>
    <div><dt>{copy.qualityLatestScore}</dt><dd>{typeof completed?.data.score === "number" ? qualityNumber(completed.data.score, locale) : "—"}</dd></div>
    <div><dt>{copy.qualityThreshold}</dt><dd>{String(run.input.threshold)}</dd></div>
    {stop && <div><dt>{copy.qualityStop}</dt><dd>{stop}</dd></div>}
  </dl>;
}

interface Version {
  iteration: number;
  score: number;
  specification: {
    title: string;
    goal: string;
    requirements: { id: string; text: string }[];
    acceptance_criteria: { requirement_id: string; given: string; when: string; then: string }[];
    failure_cases: { id: string; condition: string; expected_behavior: string }[];
  };
  evaluation: {
    rubric: Record<(typeof rubric)[number], number>;
    issues: { id: string; description: string; feedback: string }[];
  };
}

interface ReviewResult {
  versions: Version[];
  recommended_iteration: number;
  threshold: number;
  stop_reason: "accepted" | "iteration_limit" | "execution_stopped";
}

function Specification({ version, copy, runLocale }: { version: Version; copy: Copy; runLocale: Locale }) {
  const spec = version.specification;
  return <article className="quality-spec">
    <header>
      <span>{copy.qualityVersion} {version.iteration}</span>
      <h4 lang={runLocale}>{spec.title}</h4>
      <p lang={runLocale}>{spec.goal}</p>
    </header>
    <h5>{copy.qualityRequirements}</h5>
    <ul lang={runLocale}>{spec.requirements.map((item, index) => <li key={index}>{item.text}</li>)}</ul>
    <h5>{copy.qualityCriteria}</h5>
    <ol>{spec.acceptance_criteria.map((criterion, index) => <li key={index}>
      <dl>
        <div><dt>{copy.qualityGiven}</dt><dd lang={runLocale}>{criterion.given}</dd></div>
        <div><dt>{copy.qualityWhen}</dt><dd lang={runLocale}>{criterion.when}</dd></div>
        <div><dt>{copy.qualityThen}</dt><dd lang={runLocale}>{criterion.then}</dd></div>
      </dl>
    </li>)}</ol>
    <h5>{copy.qualityFailureCases}</h5>
    {spec.failure_cases.length ? spec.failure_cases.map((failure) => <p key={failure.id} lang={runLocale}>
      <strong>{failure.condition}.</strong> {failure.expected_behavior}
    </p>) : <p className="muted">{copy.qualityNoFailureCase}</p>}
  </article>;
}

export function QualityResults({ run, copy, locale }: { run: Run; copy: Copy; locale: Locale }) {
  const result = run.result as unknown as ReviewResult;
  const [picked, setPicked] = useState<number>();
  const [comparison, setComparison] = useState<number>();
  const { versions, recommended_iteration, threshold, stop_reason } = result;
  const version = versions.find(({ iteration }) => iteration === picked)
    ?? versions.find(({ iteration }) => iteration === recommended_iteration) ?? versions[0];
  const compare = versions.find(({ iteration }) => iteration === comparison && iteration !== version.iteration);
  const issues = version.evaluation.issues;
  const resolved = [...new Map(versions.filter(({ iteration }) => iteration < version.iteration)
    .flatMap((entry) => entry.evaluation.issues)
    .map((issue) => [issue.id, issue])).values()]
    .filter((issue) => !issues.some(({ id }) => id === issue.id));
  const accepted = stop_reason === "accepted";
  const StatusIcon = accepted ? CheckCircle2 : CircleAlert;
  const number = (value: number) => qualityNumber(value, locale);

  return <div className="quality-results">
    <div className="quality-outcome" data-accepted={accepted}>
      <StatusIcon size={20} aria-hidden="true" />
      <div><strong>{accepted ? copy.qualityAccepted : copy.qualityNotAccepted}</strong>
        <p>{accepted ? copy.qualityAcceptedHelp : stopLabel(run, copy) ?? copy.qualityNotAccepted}</p></div>
    </div>
    <div className="quality-history">
      <div><h4>{copy.qualityHistory}</h4><small>{copy.qualityThreshold} {number(threshold)} / 100</small></div>
      <ol aria-label={copy.qualityHistory}>{versions.map((entry) => <li key={entry.iteration}>
        <button type="button" aria-pressed={version.iteration === entry.iteration}
          onClick={() => setPicked(entry.iteration)}>
          <span>{copy.qualityVersion} {number(entry.iteration)}</span>
          <strong>{number(entry.score)}<small> / 100</small></strong>
          <span className="quality-meter" aria-hidden="true">
            <i style={{ width: `${entry.score}%` }} /><b style={{ left: `${threshold}%` }} />
          </span>
          {entry.iteration === recommended_iteration && <small>{accepted ? copy.qualityAcceptedVersion : copy.qualityBestVersion}</small>}
        </button>
      </li>)}</ol>
    </div>

    <div className="quality-review-grid">
      <section>
        <h4><FileCheck2 size={17} />{copy.qualityRubric}</h4>
        <dl className="quality-rubric">{rubric.map((criterion) => <div key={criterion}>
          <dt>{copy.qualityRubricLabels[criterion]}</dt>
          <dd><meter min={0} max={100} value={version.evaluation.rubric[criterion]}
            aria-label={copy.qualityRubricLabels[criterion]} />
            <strong>{number(version.evaluation.rubric[criterion])}</strong></dd>
        </div>)}</dl>
        <small className="muted">{copy.qualityRubricHelp}</small>
      </section>
      <section>
        <h4>{copy.qualityIssues}</h4>
        {issues.length ? <ul className="quality-issues">{issues.map((issue) => <li key={issue.id}>
          <small>{copy.qualityOutstanding}</small><strong lang={run.locale}>{issue.description}</strong>
          <p><span>{copy.qualityFeedback}</span> <span lang={run.locale}>{issue.feedback}</span></p>
        </li>)}</ul> : <p className="muted">{copy.qualityNoIssues}</p>}
        {resolved.length > 0 && <ul className="quality-issues">{resolved.map((issue) => <li key={issue.id} data-resolved="true">
          <small>{copy.qualityResolved}</small><span lang={run.locale}>{issue.description}</span>
        </li>)}</ul>}
      </section>
    </div>
    <div className="quality-compare-heading">
      <h4><GitCompareArrows size={17} />{copy.qualitySpecifications}</h4>
      {versions.length > 1 && <label>{copy.qualityCompare}
        <select value={compare?.iteration ?? ""} onChange={(event) => setComparison(Number(event.target.value) || undefined)}>
          <option value="">{copy.qualitySingleVersion}</option>
          {versions.filter(({ iteration }) => iteration !== version.iteration).map(({ iteration }) =>
            <option key={iteration} value={iteration}>{copy.qualityVersion} {number(iteration)}</option>)}
        </select>
      </label>}
    </div>
    <div className="quality-specifications" data-compare={!!compare}>
      <Specification version={version} copy={copy} runLocale={run.locale} />
      {compare && <Specification version={compare} copy={copy} runLocale={run.locale} />}
    </div>
  </div>;
}
