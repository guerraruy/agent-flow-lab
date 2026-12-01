from typing import Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime

from app.engine.contracts import JsonObject, ModelOperation
from app.engine.observation import RunContext, observed_node
from app.engine.registry import Edge, Preset, Scenario, WorkflowMetadata
from app.workflows.project_planner.contracts import (
    SPECIALISTS,
    Assessment,
    DelegationRecord,
    DelegationRequest,
    Findings,
    PlanningContext,
    ProjectInput,
    ProjectPlan,
    ResourceFinding,
    ScheduleFinding,
    Specialist,
    SpecialistRequest,
    Stop,
    SupervisorDecision,
    TechnicalFinding,
)
from app.workflows.project_planner.feasibility import BRIEFS, assess, describe_brief
from app.workflows.project_planner.simulation import (
    resources,
    scheduling,
    supervise,
    technical,
)

MAX_DELEGATIONS = 5
MAX_REVISIONS_PER_SPECIALIST = 1
CHECK_PLAN = "check_project_constraints"

Route = Literal[Specialist, "finish_plan"]


class PlannerState(TypedDict, total=False):
    input: JsonObject
    decision: JsonObject
    latest_delegation: JsonObject
    partial_result: JsonObject
    route: Route
    stop_reason: Stop
    limit_reason: str
    result: JsonObject


def planning_context(state: PlannerState) -> PlanningContext:
    partial = (
        ProjectPlan.model_validate(state["partial_result"])
        if "partial_result" in state
        else None
    )
    project = ProjectInput.model_validate(state["input"])
    return PlanningContext(
        project=project,
        assumptions=describe_brief(project),
        findings=partial.findings if partial else Findings(),
        assessment=partial.assessment if partial else None,
        history=partial.history if partial else [],
    )


def plan(value: PlanningContext, reason: Stop) -> ProjectPlan:
    findings = value.findings
    complete = bool(findings.technical and findings.resource and findings.schedule)
    issues = value.assessment.issues if value.assessment else []
    return ProjectPlan(
        project=value.project,
        findings=findings,
        assessment=value.assessment,
        feasibility="partial"
        if not complete
        else "infeasible"
        if issues
        else "feasible",
        stop_reason=reason,
        history=value.history,
    )


@observed_node
async def supervisor(state: PlannerState, runtime: Runtime[RunContext]) -> PlannerState:
    context = runtime.context
    value = planning_context(state)
    response = await context.decide(
        ModelOperation(
            "select_planning_action",
            SupervisorDecision,
            supervise,
            "Select the next planning action from current findings, assessment, and "
            "history. Delegate to a specialist only on its first visit. Use revise "
            "on later visits only if existing findings could address a constraint. "
            "Finish if the plan is ready or there is no useful next action.",
        ),
        value,
    )
    decision = response.decision
    reason: Stop
    if isinstance(decision, DelegationRequest):
        visits = sum(
            record.request.specialist == decision.specialist for record in value.history
        )
        if (decision.action == "revise") != (visits > 0):
            raise ValueError("Delegation action does not match specialist history")
        revisions = max(0, visits - 1)
        if len(value.history) >= MAX_DELEGATIONS:
            reason = "delegation_limit"
        elif visits and revisions >= MAX_REVISIONS_PER_SPECIALIST:
            reason = "revision_limit"
        else:
            await context.route(
                "supervisor",
                decision.specialist,
                {
                    **decision.model_dump(mode="json"),
                    "number": len(value.history) + 1,
                },
            )
            return {
                "decision": decision.model_dump(mode="json"),
                "route": decision.specialist,
            }
    else:
        feasibility = plan(value, "execution_stopped").feasibility
        reason = {
            "feasible": "plan_ready",
            "infeasible": "unresolved_constraints",
            "partial": "incomplete_findings",
        }[feasibility]
    await context.route("supervisor", "finish_plan", {"stop_reason": reason})
    return {"route": "finish_plan", "stop_reason": reason}


def specialist_request(state: PlannerState) -> SpecialistRequest:
    return SpecialistRequest(
        context=planning_context(state),
        request=DelegationRequest.model_validate(state["decision"]),
    )


async def record_finding(
    request: SpecialistRequest,
    finding: TechnicalFinding | ResourceFinding | ScheduleFinding,
    context: RunContext,
) -> PlannerState:
    value = request.context
    if isinstance(finding, TechnicalFinding):
        value.findings.technical = finding
        choice = finding.scope
    elif isinstance(finding, ResourceFinding):
        value.findings.resource = finding
        choice = finding.procurement
    else:
        value.findings.schedule = finding
        choice = finding.strategy

    async def check() -> Assessment:
        return assess(value.project, value.findings)

    value.assessment = await context.tool(
        CHECK_PLAN,
        {
            "project": value.project.model_dump(mode="json"),
            "findings": value.findings.model_dump(mode="json"),
        },
        check,
        output=lambda result: result.model_dump(mode="json"),
    )
    record = DelegationRecord(
        number=len(value.history) + 1,
        request=request.request,
        finding=choice,
        assigned_people=finding.assigned_people
        if isinstance(finding, ResourceFinding)
        else None,
        issues=value.assessment.issues,
    )
    value.history.append(record)
    await context.route(
        request.request.specialist,
        "supervisor",
        {
            "action": "return",
            "number": record.number,
            "finding": record.finding,
            "issues": record.issues,
        },
    )
    return {
        "latest_delegation": record.model_dump(mode="json"),
        "partial_result": plan(value, "execution_stopped").model_dump(mode="json"),
    }


@observed_node
async def technical_specialist(
    state: PlannerState, runtime: Runtime[RunContext]
) -> PlannerState:
    request = specialist_request(state)
    finding = await runtime.context.decide(
        ModelOperation(
            "propose_project_scope",
            TechnicalFinding,
            technical,
            "Choose full or core scope from the project goals, prior decisions "
            "and computed constraints. Choose core scope if full scope is infeasible.",
        ),
        request,
    )
    return await record_finding(request, finding, runtime.context)


@observed_node
async def resource_specialist(
    state: PlannerState, runtime: Runtime[RunContext]
) -> PlannerState:
    request = specialist_request(state)
    finding = await runtime.context.decide(
        ModelOperation(
            "allocate_project_resources",
            ResourceFinding,
            resources,
            "Choose a procurement option and a staffing level within the supplied "
            "team size. Account for earlier findings and unresolved constraints.",
        ),
        request,
    )
    return await record_finding(request, finding, runtime.context)


@observed_node
async def schedule_specialist(
    state: PlannerState, runtime: Runtime[RunContext]
) -> PlannerState:
    request = specialist_request(state)
    finding = await runtime.context.decide(
        ModelOperation(
            "choose_schedule_strategy",
            ScheduleFinding,
            scheduling,
            "Choose serial or parallel work based on the project deadline, "
            "available staffing, dependencies, and earlier findings.",
        ),
        request,
    )
    return await record_finding(request, finding, runtime.context)


@observed_node
async def finish_plan(
    state: PlannerState, runtime: Runtime[RunContext]
) -> PlannerState:
    reason = state["stop_reason"]
    output: PlannerState = {
        "result": plan(planning_context(state), reason).model_dump(mode="json"),
    }
    if reason in ("delegation_limit", "revision_limit"):
        output["limit_reason"] = reason
    return output


def selected_route(state: PlannerState) -> Route:
    return state["route"]


NODES = (
    supervisor,
    technical_specialist,
    resource_specialist,
    schedule_specialist,
    finish_plan,
)
EDGES = [
    *(Edge(source="supervisor", target=specialist) for specialist in SPECIALISTS),
    *(Edge(source=specialist, target="supervisor") for specialist in SPECIALISTS),
    Edge(source="supervisor", target="finish_plan"),
]


def compile_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(PlannerState, context_schema=RunContext)
    for node in NODES:
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", selected_route)
    for specialist in SPECIALISTS:
        graph.add_edge(specialist, "supervisor")
    graph.add_edge("finish_plan", END)
    return graph.compile(checkpointer=checkpointer)


PRESETS = [
    ProjectInput(
        objective="commerce_launch", budget_eur=27_000, deadline_days=30, team_size=4
    ),
    ProjectInput(
        objective="language_app", budget_eur=25_000, deadline_days=24, team_size=3
    ),
    ProjectInput(
        objective="internal_dashboard", budget_eur=13_000, deadline_days=21, team_size=3
    ),
]

PROJECT_PLANNER = Scenario(
    input_model=ProjectInput,
    result_model=ProjectPlan,
    compile_graph=compile_graph,
    max_models=MAX_DELEGATIONS * 2 + 1,
    max_tools=MAX_DELEGATIONS,
    metadata=WorkflowMetadata(
        id="project_planner",
        title={
            "en": "Intelligent Project Planner",
            "it": "Pianificatore di progetti intelligente",
            "pt-BR": "Planejador Inteligente de Projetos",
        },
        nodes=[node.__name__ for node in NODES],
        edges=EDGES,
        presets=[
            Preset(
                id=preset.objective,
                label=dict(
                    zip(
                        ("en", "it", "pt-BR"),
                        BRIEFS[preset.objective].names,
                        strict=True,
                    )
                ),
                input=preset.model_dump(mode="json"),
            )
            for preset in PRESETS
        ],
        input_schema=ProjectInput.model_json_schema(),
        result_schema=ProjectPlan.model_json_schema(),
        allowed_tools=[CHECK_PLAN],
    ),
)
