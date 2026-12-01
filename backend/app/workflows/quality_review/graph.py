from typing import Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime

from app.engine.contracts import JsonObject, ModelOperation
from app.engine.observation import RunContext, observed_node
from app.engine.registry import Edge, Preset, Scenario, WorkflowMetadata
from app.workflows.quality_review.contracts import (
    Evaluation,
    EvaluatorRequest,
    GeneratorRequest,
    ReviewInput,
    ReviewResult,
    Specification,
    StopReason,
    Version,
)
from app.workflows.quality_review.examples import EXAMPLES, make_brief
from app.workflows.quality_review.simulation import (
    evaluate,
    generate,
    validate_specification,
)

Route = Literal["generate_specification", "finish_review"]


class ReviewState(TypedDict, total=False):
    input: JsonObject
    draft: JsonObject
    review: JsonObject
    partial_result: JsonObject
    route: Route
    stop_reason: StopReason
    limit_reason: str
    result: JsonObject


@observed_node
async def generate_specification(
    state: ReviewState, runtime: Runtime[RunContext]
) -> ReviewState:
    context = runtime.context
    value = ReviewInput.model_validate(state["input"])
    previous = Version.model_validate(state["review"]) if "review" in state else None
    draft = await context.decide(
        ModelOperation(
            "draft_specification",
            Specification,
            generate,
            "Draft a focused feature specification covering the supplied requirement "
            "IDs, verifiable given/when/then criteria, and a relevant failure case. "
            "When revising, address supplied feedback while preserving valid content "
            "and the original scope. Do not invent requirement IDs.",
        ),
        GeneratorRequest(
            locale=context.locale,
            brief=make_brief(value, context.locale),
            previous=previous.specification if previous else None,
            feedback=previous.evaluation.issues if previous else [],
        ),
    )
    await context.route("generate_specification", "evaluate_specification")
    return {"draft": draft.model_dump(mode="json")}


@observed_node
async def evaluate_specification(
    state: ReviewState, runtime: Runtime[RunContext]
) -> ReviewState:
    context = runtime.context
    value = ReviewInput.model_validate(state["input"])
    brief = make_brief(value, context.locale)
    draft = Specification.model_validate(state["draft"])
    validation = await context.tool(
        "validate_specification",
        {
            "required_ids": [item.id for item in brief.requirements],
            "requirement_ids": [item.id for item in draft.requirements],
            "criteria_ids": [item.requirement_id for item in draft.acceptance_criteria],
        },
        lambda: validate_specification(brief, draft),
        output=lambda result: result.model_dump(mode="json"),
    )
    evaluation = await context.decide(
        ModelOperation(
            "judge_specification",
            Evaluation,
            evaluate,
            "Evaluate the specification using the brief and validation results. "
            "Score each rubric dimension from 0 to 100. Give concrete issues and "
            "actionable feedback with stable IDs. Do not infer missing requirements "
            "or give credit for unverified acceptance criteria.",
        ),
        EvaluatorRequest(
            locale=context.locale,
            brief=brief,
            specification=draft,
            validation=validation,
        ),
    )
    versions = (
        ReviewResult.model_validate(state["partial_result"]).versions
        if "partial_result" in state
        else []
    )
    review = Version(
        iteration=len(versions) + 1,
        specification=draft,
        evaluation=evaluation,
        validation=validation,
        score=evaluation.score,
    )
    versions.append(review)
    best = max(
        versions,
        key=lambda version: (
            version.validation.passes,
            version.score,
            version.iteration,
        ),
    )
    partial = ReviewResult(
        threshold=value.threshold,
        max_iterations=value.max_iterations,
        stop_reason="execution_stopped",
        recommended_iteration=best.iteration,
        versions=versions,
    )
    reason: StopReason = (
        "accepted"
        if validation.passes and review.score >= value.threshold
        else "iteration_limit"
        if review.iteration >= value.max_iterations
        else "execution_stopped"
    )
    route: Route = (
        "generate_specification" if reason == "execution_stopped" else "finish_review"
    )
    await context.route(
        "evaluate_specification",
        route,
        {
            "iteration": review.iteration,
            "score": review.score,
            "threshold": value.threshold,
            "feedback_ids": [issue.id for issue in evaluation.issues],
            "stop_reason": reason if route == "finish_review" else None,
        },
    )
    return {
        "review": review.model_dump(mode="json"),
        "partial_result": partial.model_dump(mode="json"),
        "route": route,
        "stop_reason": reason,
    }


@observed_node
async def finish_review(
    state: ReviewState, runtime: Runtime[RunContext]
) -> ReviewState:
    result = ReviewResult.model_validate(state["partial_result"])
    result.stop_reason = state["stop_reason"]
    if result.stop_reason == "accepted":
        result.recommended_iteration = result.versions[-1].iteration
    update: ReviewState = {"result": result.model_dump(mode="json")}
    if result.stop_reason == "iteration_limit":
        update["limit_reason"] = "iteration_limit"
    return update


def review_route(state: ReviewState) -> Route:
    return state["route"]


NODES = (generate_specification, evaluate_specification, finish_review)


def compile_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(ReviewState, context_schema=RunContext)
    for node in NODES:
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "generate_specification")
    graph.add_edge("generate_specification", "evaluate_specification")
    graph.add_conditional_edges("evaluate_specification", review_route)
    graph.add_edge("finish_review", END)
    return graph.compile(checkpointer=checkpointer)


QUALITY_REVIEW = Scenario(
    input_model=ReviewInput,
    result_model=ReviewResult,
    compile_graph=compile_graph,
    max_models=6,
    max_tools=3,
    metadata=WorkflowMetadata(
        id="quality_review",
        title={
            "en": "Quality Review Agent",
            "it": "Agente di revisione qualità",
            "pt-BR": "Agente de revisão de qualidade",
        },
        nodes=[node.__name__ for node in NODES],
        edges=[
            Edge(source="generate_specification", target="evaluate_specification"),
            Edge(source="evaluate_specification", target="generate_specification"),
            Edge(source="evaluate_specification", target="finish_review"),
        ],
        presets=[
            Preset(
                id=feature,
                label={
                    locale: examples[feature][0]
                    for locale, examples in EXAMPLES.items()
                },
                input=ReviewInput(feature=feature).model_dump(mode="json"),
            )
            for feature in EXAMPLES["en"]
        ],
        input_schema=ReviewInput.model_json_schema(),
        result_schema=ReviewResult.model_json_schema(),
        allowed_tools=["validate_specification"],
    ),
)
