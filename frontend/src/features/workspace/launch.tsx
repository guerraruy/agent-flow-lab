import { Activity, ChartColumn, CircleAlert, GitMerge } from "lucide-react";

import type { Copy, Locale } from "../../lib/catalogue";
import { launchFields, type JsonObject, type LaunchWorkflow } from "./api";

const riskOptions = ["normal", "retry", "partial"] as const;
type Branch = "market_analysis" | "financial_analysis" | "risk_analysis";
type LaunchField = (typeof launchFields)[number];
type Interpretation = { findings: string[] };
type FinancialFacts = {
  currency: "EUR";
  variable_cost_eur: number;
  annual_demand: number;
  operating_margin_percent: number | null;
  year_one_net_cents: number;
  break_even_demand: number | null;
  quarters: { quarter: number; revenue_cents: number; operating_cost_cents: number }[];
};
type LaunchResult = {
  assumptions: Record<LaunchField, number> & { product: "language_learning" | "productivity" | "small_business" };
  missing: Branch[];
  recommendation: "go" | "conditional_go" | "no_go" | "insufficient";
  summary: Interpretation;
  reports: {
    market_analysis: {
      facts: { comparable_offers: number; benchmark_eur: number; top_segment_percent: number };
      interpretation: Interpretation;
    } | null;
    financial_analysis: {
      facts: FinancialFacts;
      interpretation: Interpretation;
      sensitivity: { demand_change_percent: number; annual_demand: number; year_one_net_cents: number }[];
    } | null;
    risk_analysis: { interpretation: Interpretation } | null;
  };
};

export function LaunchInputs({ workflow, input, setInput, copy }: {
  workflow: LaunchWorkflow; input: JsonObject; setInput: (input: JsonObject) => void; copy: Copy;
}) {
  return <>
    <p className="launch-disclosure">{copy.fictionalLaunch}</p>
    <div className="launch-inputs">
      {launchFields.map((field) => {
        const { minimum, maximum } = workflow.input_schema.properties[field];
        return <label key={field}>{copy[field]}
          <input required type="number" step={1} min={minimum} max={maximum}
            value={typeof input[field] === "number" ? input[field] : ""}
            aria-describedby={field === "demand_percent" ? "demand-basis" : undefined}
            onChange={(event) => setInput({ ...input, [field]: event.target.value === "" ? null : event.target.valueAsNumber })} />
        </label>;
      })}
    </div>
    <small id="demand-basis">{copy.demandBasis}</small>
    <details className="fixture-controls">
      <summary>{copy.failureDemo}</summary>
      <div className="launch-risk-control">
        <label htmlFor="launch-risk-demo">{copy.risk_analysis}</label>
        <select id="launch-risk-demo" value={typeof input.risk_demo === "string" ? input.risk_demo : "normal"}
          onChange={(event) => setInput({ ...input, risk_demo: event.target.value })}>
          {riskOptions.map((option) => <option key={option} value={option}>{copy[`riskDemo_${option}`]}</option>)}
        </select>
      </div>
    </details>
  </>;
}

function Findings({ content, lang }: { content: Interpretation; lang: Locale }) {
  return <ul className="launch-findings" lang={lang}>
    {content.findings.map((finding) => <li key={finding}>{finding}</li>)}
  </ul>;
}

function Forecast({ finance, copy, locale, money }: {
  finance: NonNullable<LaunchResult["reports"]["financial_analysis"]>;
  copy: Copy; locale: Locale; money: (cents: number) => string;
}) {
  const { facts, sensitivity } = finance;
  const pct = new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 1 });
  const units = (value: number) => value.toLocaleString(locale);
  const maxQuarter = Math.max(1, ...facts.quarters.flatMap((quarter) => [quarter.revenue_cents, quarter.operating_cost_cents]));
  const maxChange = Math.max(1, ...sensitivity.map((point) => Math.abs(point.year_one_net_cents)));
  return <>
    <dl className="launch-kpis">
      <div><dt>{copy.yearOneNet}</dt><dd data-negative={facts.year_one_net_cents < 0}>{money(facts.year_one_net_cents)}</dd></div>
      <div><dt>{copy.operatingMargin}</dt><dd>{facts.operating_margin_percent === null ? copy.notApplicable : pct.format(facts.operating_margin_percent / 100)}</dd></div>
      <div><dt>{copy.annualDemand}</dt><dd>{units(facts.annual_demand)}</dd></div>
      <div><dt>{copy.breakEvenDemand}</dt><dd>{facts.break_even_demand === null ? copy.notApplicable : units(facts.break_even_demand)}</dd></div>
    </dl>
    <div className="launch-charts">
      <figure className="launch-chart">
        <figcaption><ChartColumn size={17} />{copy.revenueAndCost}</figcaption>
        <div className="launch-chart-key"><span>{copy.revenue}</span><span>{copy.operatingCost}</span></div>
        <ol className="quarter-bars">
          {facts.quarters.map((quarter) => <li key={quarter.quarter}>
            <strong>{copy.quarterShort}{quarter.quarter}</strong>
            <div className="quarter-series">
              <div><i style={{ width: `${quarter.revenue_cents / maxQuarter * 100}%` }} aria-hidden="true" />
                <span aria-label={`${copy.revenue} ${money(quarter.revenue_cents)}`}>{money(quarter.revenue_cents)}</span></div>
              <div><i style={{ width: `${quarter.operating_cost_cents / maxQuarter * 100}%` }} aria-hidden="true" />
                <span aria-label={`${copy.operatingCost} ${money(quarter.operating_cost_cents)}`}>{money(quarter.operating_cost_cents)}</span></div>
            </div>
          </li>)}
        </ol>
      </figure>
      <figure className="launch-chart">
        <figcaption><Activity size={17} />{copy.sensitivityTitle}</figcaption>
        <p className="muted">{copy.sensitivityHelp}</p>
        <ol className="sensitivity-bars">
          {sensitivity.map((point) => {
            const change = point.demand_change_percent;
            const net = point.year_one_net_cents;
            const width = Math.abs(net) / maxChange * 50;
            const label = change === 0 ? copy.sensitivityBase : `${change > 0 ? "+" : ""}${pct.format(change / 100)}`;
            return <li key={change}>
              <div><span>{label} <small>· {units(point.annual_demand)}</small></span><strong>{money(net)}</strong></div>
              <div className="sensitivity-track" aria-hidden="true">
                <i data-negative={net < 0} style={{ width: `${width}%`, left: `${net < 0 ? 50 - width : 50}%` }} />
              </div>
            </li>;
          })}
        </ol>
      </figure>
    </div>
  </>;
}

export function LaunchAnalysis({ result, copy, locale, runLocale }: {
  result: JsonObject; copy: Copy; locale: Locale; runLocale: Locale;
}) {
  // The execution API validates the scenario result against LaunchResult before persisting it.
  const analysis = result as LaunchResult;
  const { reports, assumptions, recommendation, missing, summary } = analysis;
  const finance = reports.financial_analysis;
  const market = reports.market_analysis;
  const risk = reports.risk_analysis;
  const currency = new Intl.NumberFormat(locale, { style: "currency", currency: "EUR", maximumFractionDigits: 0 });
  const money = (cents: number) => currency.format(cents / 100);
  return <div className="launch-report">
    <article className="launch-verdict" data-verdict={recommendation}>
      <div><GitMerge size={17} /><span>{copy[assumptions.product]}</span><strong>{copy[recommendation]}</strong></div>
      <Findings content={summary} lang={runLocale} />
      <p className="launch-disclosure">{copy.fictionalLaunch}</p>
    </article>
    {missing.length > 0 && <div className="launch-warning">
      <CircleAlert size={18} /><div><strong>{copy.incompleteAnalysis}</strong>
        <p>{missing.map((branch) => copy[branch]).join(", ")}</p></div>
    </div>}
    {finance && <Forecast finance={finance} copy={copy} locale={locale} money={money} />}
    <div className="launch-evidence">
      {market && <section>
        <h4>{copy.market_analysis}</h4>
        <Findings content={market.interpretation} lang={runLocale} />
        <dl className="launch-facts">
          <div><dt>{copy.medianPrice}</dt><dd>{currency.format(market.facts.benchmark_eur)}</dd></div>
          <div><dt>{copy.topSegment}</dt><dd>{new Intl.NumberFormat(locale, { style: "percent" }).format(market.facts.top_segment_percent / 100)}</dd></div>
        </dl>
      </section>}
      {risk && <section><h4>{copy.risk_analysis}</h4><Findings content={risk.interpretation} lang={runLocale} /></section>}
      {finance && <section><h4>{copy.financial_analysis}</h4><Findings content={finance.interpretation} lang={runLocale} /></section>}
    </div>
    <details className="launch-assumptions">
      <summary>{copy.analysisAssumptions}</summary>
      <dl className="launch-facts">
        {launchFields.map((field) => <div key={field}><dt>{copy[field]}</dt>
          <dd>{field === "demand_percent"
            ? new Intl.NumberFormat(locale, { style: "percent" }).format(assumptions[field] / 100)
            : currency.format(assumptions[field])}</dd></div>)}
        {finance && <div><dt>{copy.variableCost}</dt><dd>{currency.format(finance.facts.variable_cost_eur)}</dd></div>}
      </dl>
    </details>
  </div>;
}
