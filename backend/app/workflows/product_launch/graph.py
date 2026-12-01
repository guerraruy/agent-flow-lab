import asyncio
from collections.abc import Callable
from operator import or_
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from pydantic import Field

from app.engine.contracts import (
    Contract,
    EventDetails,
    JsonObject,
    Locale,
    ModelOperation,
)
from app.engine.observation import RunContext, current_invocation, observed_node
from app.engine.registry import Edge, Preset, Scenario, WorkflowMetadata
from app.workflows.product_launch.analytics import (
    Branch,
    FinancialFacts,
    LaunchInput,
    MarketFacts,
    RiskFacts,
    SensitivityPoint,
    financial_facts,
    market_facts,
    risk_facts,
    sensitivity,
)
from app.workflows.product_launch.messages import FINDINGS

Recommendation = Literal["go", "conditional_go", "no_go", "insufficient"]
BRANCHES: tuple[Branch, ...] = (
    "market_analysis",
    "financial_analysis",
    "risk_analysis",
)


class Interpretation(Contract):
    findings: list[Annotated[str, Field(min_length=1, max_length=400)]] = Field(
        min_length=1, max_length=5
    )


class MarketReport(Contract):
    facts: MarketFacts
    interpretation: Interpretation


class FinanceReport(Contract):
    facts: FinancialFacts
    sensitivity: list[SensitivityPoint]
    interpretation: Interpretation


class RiskReport(Contract):
    facts: RiskFacts
    interpretation: Interpretation


class Reports(Contract):
    market_analysis: MarketReport | None = None
    financial_analysis: FinanceReport | None = None
    risk_analysis: RiskReport | None = None


class LaunchResult(Contract):
    assumptions: LaunchInput
    reports: Reports
    missing: list[Branch]
    recommendation: Recommendation
    summary: Interpretation


class LaunchState(TypedDict, total=False):
    input: JsonObject
    # Each parallel writer owns one branch key.
    reports: Annotated[dict[Branch, JsonObject], or_]
    assessment: JsonObject
    result: JsonObject


class MarketRequest(MarketFacts):
    locale: Locale


class FinanceRequest(FinancialFacts):
    locale: Locale


class RiskRequest(RiskFacts):
    locale: Locale


class SynthesisRequest(Contract):
    locale: Locale
    recommendation: Recommendation
    reports: Reports


def interpret_market(value: MarketRequest) -> Interpretation:
    return Interpretation(
        findings=[FINDINGS[value.locale]["premium" if value.premium else "competitive"]]
    )


def interpret_finance(value: FinanceRequest) -> Interpretation:
    key = "profitable" if value.year_one_net_cents >= 0 else "loss"
    return Interpretation(findings=[FINDINGS[value.locale][key]])


def interpret_risk(value: RiskRequest) -> Interpretation:
    findings = FINDINGS[value.locale]
    return Interpretation(
        findings=[
            findings[value.product],
            *([findings["optimistic"]] if value.optimistic_demand else []),
            *([findings["commitment"]] if value.high_fixed_commitment else []),
        ],
    )


def interpret_recommendation(value: SynthesisRequest) -> Interpretation:
    summary = [FINDINGS[value.locale][value.recommendation]]
    if value.recommendation == "conditional_go":
        market, risk = value.reports.market_analysis, value.reports.risk_analysis
        if market and market.facts.premium:
            summary.extend(market.interpretation.findings)
        if risk and (risk.facts.optimistic_demand or risk.facts.high_fixed_commitment):
            summary.extend(risk.interpretation.findings)
    return Interpretation(findings=summary)


class RiskSourceUnavailable(Exception):
    """The demo risk source can fail temporarily or exhaust its retry."""


async def calculate[T: Contract](
    context: RunContext,
    name: str,
    value: LaunchInput,
    calculate_facts: Callable[[], T],
    component: Literal["pandas", "python_tools"],
    attempt: int = 1,
) -> T:
    return await context.tool(
        name,
        {"input": value.model_dump(mode="json"), "attempt": attempt},
        lambda: asyncio.to_thread(calculate_facts),
        component=component,
        output=lambda result: {"output": result.model_dump(mode="json")},
    )


@observed_node
async def validate_brief(state: LaunchState, runtime: Runtime[RunContext]) -> None:
    LaunchInput.model_validate(state["input"])
    for branch in BRANCHES:
        await runtime.context.route("validate_brief", branch)


@observed_node
async def market_analysis(
    state: LaunchState, runtime: Runtime[RunContext]
) -> LaunchState:
    value = LaunchInput.model_validate(state["input"])
    context = runtime.context
    facts = await calculate(
        context, "summarize_market", value, lambda: market_facts(value), "pandas"
    )
    review = await context.decide(
        ModelOperation(
            "interpret_market",
            Interpretation,
            interpret_market,
            "Explain the product's market position and competition from the supplied "
            "market facts in up to three short findings.",
        ),
        MarketRequest(**facts.model_dump(), locale=context.locale),
    )
    await context.route("market_analysis", "aggregate_analysis")
    return {
        "reports": {
            "market_analysis": MarketReport(
                facts=facts, interpretation=review
            ).model_dump(mode="json")
        }
    }


@observed_node
async def financial_analysis(
    state: LaunchState, runtime: Runtime[RunContext]
) -> LaunchState:
    value = LaunchInput.model_validate(state["input"])
    context = runtime.context
    facts = await calculate(
        context, "forecast_quarters", value, lambda: financial_facts(value), "pandas"
    )
    points = await context.tool(
        "demand_sensitivity",
        {"quarterly_demand": [q.demand for q in facts.quarters]},
        lambda: asyncio.to_thread(sensitivity, value, facts),
        component="numpy",
        output=lambda points: {"points": [p.model_dump(mode="json") for p in points]},
    )
    review = await context.decide(
        ModelOperation(
            "interpret_finance",
            Interpretation,
            interpret_finance,
            "Explain profitability and break-even implications in up to three short "
            "findings. Treat all given financial figures as computed and do not "
            "recalculate or invent figures.",
        ),
        FinanceRequest(**facts.model_dump(), locale=context.locale),
    )
    await context.route("financial_analysis", "aggregate_analysis")
    report = FinanceReport(facts=facts, sensitivity=points, interpretation=review)
    return {"reports": {"financial_analysis": report.model_dump(mode="json")}}


def read_risk(value: LaunchInput, attempt: int) -> RiskFacts:
    if value.risk_demo == "partial" or (value.risk_demo == "retry" and attempt == 1):
        raise RiskSourceUnavailable
    return risk_facts(value)


async def assess_risk(value: LaunchInput, context: RunContext) -> RiskReport:
    try:
        facts = await calculate(
            context,
            "assess_risk_inputs",
            value,
            lambda: read_risk(value, 1),
            "python_tools",
        )
    except RiskSourceUnavailable:
        invocation = current_invocation.get()
        await context.emit(
            EventDetails(
                type="retry.scheduled",
                component="python_tools",
                node_id="risk_analysis",
                parent_operation_id=invocation.operation_id if invocation else None,
                data={
                    "operation": "assess_risk_inputs",
                    "next_attempt": 2,
                    "reason": "risk_source_unavailable",
                },
            )
        )
        facts = await calculate(
            context,
            "assess_risk_inputs",
            value,
            lambda: read_risk(value, 2),
            "python_tools",
            attempt=2,
        )
    review = await context.decide(
        ModelOperation(
            "interpret_risks",
            Interpretation,
            interpret_risk,
            "Identify dependencies, risks, and uncertainties from the supplied "
            "fictional risk facts in up to three short findings.",
        ),
        RiskRequest(**facts.model_dump(), locale=context.locale),
    )
    return RiskReport(facts=facts, interpretation=review)


async def risk_analysis(
    state: LaunchState, runtime: Runtime[RunContext]
) -> LaunchState:
    context = runtime.context
    value = LaunchInput.model_validate(state["input"])
    try:
        report = await context.observe(
            "node", "risk_analysis", lambda: assess_risk(value, context)
        )
    except RiskSourceUnavailable:
        report = None
    await context.route("risk_analysis", "aggregate_analysis")
    return (
        {"reports": {"risk_analysis": report.model_dump(mode="json")}} if report else {}
    )


def recommendation(reports: Reports) -> Recommendation:
    market, finance, risk = (
        reports.market_analysis,
        reports.financial_analysis,
        reports.risk_analysis,
    )
    if not (market and finance and risk):
        return "insufficient"
    if finance.facts.year_one_net_cents < 0:
        return "no_go"
    if (
        market.facts.premium
        or risk.facts.optimistic_demand
        or risk.facts.high_fixed_commitment
        or any(point.year_one_net_cents < 0 for point in finance.sensitivity)
    ):
        return "conditional_go"
    return "go"


@observed_node
async def aggregate_analysis(
    state: LaunchState, runtime: Runtime[RunContext]
) -> LaunchState:
    reports = Reports.model_validate(state["reports"])
    missing = [branch for branch in BRANCHES if branch not in state["reports"]]
    await runtime.context.route("aggregate_analysis", "recommend_launch")
    return {
        "assessment": {"missing": missing, "recommendation": recommendation(reports)}
    }


class Assessment(Contract):
    missing: list[Branch]
    recommendation: Recommendation


@observed_node
async def recommend_launch(
    state: LaunchState, runtime: Runtime[RunContext]
) -> LaunchState:
    reports = Reports.model_validate(state["reports"])
    assessment = Assessment.model_validate(state["assessment"])
    context = runtime.context
    summary = await context.decide(
        ModelOperation(
            "summarize_launch",
            Interpretation,
            interpret_recommendation,
            "Explain the given recommendation using the available branch reports "
            "in up to three short findings. Acknowledge any missing report and do "
            "not override the recommendation or invent data.",
        ),
        SynthesisRequest(
            locale=context.locale,
            recommendation=assessment.recommendation,
            reports=reports,
        ),
    )
    result = LaunchResult(
        assumptions=LaunchInput.model_validate(state["input"]),
        reports=reports,
        missing=assessment.missing,
        recommendation=assessment.recommendation,
        summary=summary,
    )
    return {"result": result.model_dump(mode="json")}


NODES = (
    validate_brief,
    market_analysis,
    financial_analysis,
    risk_analysis,
    aggregate_analysis,
    recommend_launch,
)


def compile_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(LaunchState, context_schema=RunContext)
    for node in NODES:
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "validate_brief")
    for branch in BRANCHES:
        graph.add_edge("validate_brief", branch)
    graph.add_edge(list(BRANCHES), "aggregate_analysis")
    graph.add_edge("aggregate_analysis", "recommend_launch")
    graph.add_edge("recommend_launch", END)
    return graph.compile(checkpointer=checkpointer)


PRODUCT_LAUNCH = Scenario(
    input_model=LaunchInput,
    result_model=LaunchResult,
    compile_graph=compile_graph,
    max_models=4,
    max_tools=5,
    metadata=WorkflowMetadata(
        id="product_launch",
        title={
            "en": "Product Launch Analyzer",
            "it": "Analisi del lancio di prodotto",
            "pt-BR": "Análise de lançamento de produto",
        },
        nodes=[node.__name__ for node in NODES],
        edges=[
            *[Edge(source="validate_brief", target=branch) for branch in BRANCHES],
            *[Edge(source=branch, target="aggregate_analysis") for branch in BRANCHES],
            Edge(source="aggregate_analysis", target="recommend_launch"),
        ],
        presets=[
            Preset(
                id="language_learning",
                label={
                    "en": "Language-learning platform",
                    "it": "Piattaforma per le lingue",
                    "pt-BR": "Plataforma de idiomas",
                },
                input=LaunchInput(
                    product="language_learning",
                    price_eur=15,
                    demand_percent=100,
                    investment_eur=35_000,
                    monthly_cost_eur=4_000,
                ).model_dump(mode="json"),
            ),
            Preset(
                id="productivity",
                label={
                    "en": "Team productivity app",
                    "it": "App di produttività per team",
                    "pt-BR": "App de produtividade para equipes",
                },
                input=LaunchInput(
                    product="productivity",
                    price_eur=12,
                    demand_percent=100,
                    investment_eur=48_000,
                    monthly_cost_eur=6_000,
                ).model_dump(mode="json"),
            ),
            Preset(
                id="small_business",
                label={
                    "en": "Small-business SaaS",
                    "it": "SaaS per piccole imprese",
                    "pt-BR": "SaaS para pequenas empresas",
                },
                input=LaunchInput(
                    product="small_business",
                    price_eur=45,
                    demand_percent=100,
                    investment_eur=55_000,
                    monthly_cost_eur=8_000,
                ).model_dump(mode="json"),
            ),
        ],
        input_schema=LaunchInput.model_json_schema(),
        result_schema=LaunchResult.model_json_schema(),
        allowed_tools=[
            "summarize_market",
            "forecast_quarters",
            "demand_sensitivity",
            "assess_risk_inputs",
        ],
    ),
)
