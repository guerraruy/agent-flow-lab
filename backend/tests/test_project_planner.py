import asyncio
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from mcp import ClientSession

from app.engine.contracts import EventDetails, SimulationModel
from app.engine.observation import RunContext
from app.persistence.executions import ExecutionStore
from app.workflows.project_planner.contracts import (
    Findings,
    ProjectInput,
    ProjectPlan,
    ResourceFinding,
    ScheduleFinding,
    TechnicalFinding,
)
from app.workflows.project_planner.feasibility import assess, validate_schedule
from app.workflows.project_planner.graph import PROJECT_PLANNER


def test_supervisor_routes_and_revises_in_response_to_constraints() -> None:
    async def execute(project: ProjectInput) -> tuple[ProjectPlan, list[EventDetails]]:
        store = Mock(spec=ExecutionStore)
        store.append = AsyncMock()
        run_id = uuid4()
        scenario = PROJECT_PLANNER
        context = RunContext(
            run_id,
            "en",
            store,
            SimulationModel(),
            frozenset(scenario.metadata.allowed_tools),
            scenario.max_models,
            scenario.max_tools,
            Mock(spec=ClientSession),
        )
        result = await scenario.compile_graph(InMemorySaver()).ainvoke(
            {"input": project.model_dump(mode="json")},
            {"configurable": {"thread_id": str(run_id)}, "recursion_limit": 20},
            context=context,
        )
        routes = [
            call.args[1]
            for call in store.append.await_args_list
            if call.args[1].type == "route.selected"
        ]
        return ProjectPlan.model_validate(result["result"]), routes

    project = ProjectInput.model_validate(PROJECT_PLANNER.metadata.presets[0].input)
    normal, normal_routes = asyncio.run(execute(project))
    impossible, impossible_routes = asyncio.run(
        execute(
            ProjectInput(
                objective=project.objective,
                budget_eur=500,
                deadline_days=3,
                team_size=1,
            )
        )
    )

    assert normal.feasibility == "feasible"
    assert normal.stop_reason == "plan_ready"
    assert [entry.request.specialist for entry in normal.history] == [
        "technical_specialist",
        "resource_specialist",
        "schedule_specialist",
    ]
    assert impossible.feasibility == "infeasible"
    assert impossible.stop_reason == "unresolved_constraints"
    assert impossible.history[0].request.specialist == "resource_specialist"
    assert impossible.history[1].request.specialist == "schedule_specialist"
    assert impossible.history[-1].request.action == "revise"
    assert impossible.history[-1].finding == "core_scope"
    assert impossible.assessment
    assert set(impossible.assessment.issues) == {
        "over_budget",
        "past_deadline",
        "over_capacity",
    }
    for result, routes in ((normal, normal_routes), (impossible, impossible_routes)):
        assert [
            event.data["number"]
            for event in routes
            if event.data.get("action") == "return"
        ] == [entry.number for entry in result.history]
        assert routes[-1].data["stop_reason"] == result.stop_reason


def test_planner_calculations_check_budget_staffing_and_dependencies() -> None:
    project = ProjectInput(
        objective="language_app", budget_eur=21_820, deadline_days=24, team_size=3
    )
    findings = Findings(
        technical=TechnicalFinding(scope="full_scope"),
        resource=ResourceFinding(procurement="standard_tools", assigned_people=3),
        schedule=ScheduleFinding(strategy="parallel_work"),
    )
    good = assess(project, findings)
    assert good.budget
    assert (
        good.budget.person_days,
        good.budget.labor_eur,
        good.budget.tools_eur,
        good.budget.total_eur,
    ) == (
        49,
        18_620,
        3200,
        21_820,
    )
    assert (good.duration_days, good.peak_people, good.capacity_person_days) == (
        23,
        3,
        72,
    )
    assert not good.issues

    project.budget_eur -= 1
    findings.resource.assigned_people = 2
    constrained = assess(project, findings)
    assert (
        constrained.duration_days,
        constrained.peak_people,
        constrained.capacity_person_days,
    ) == (30, 2, 48)
    assert set(constrained.issues) == {"over_budget", "past_deadline", "over_capacity"}
    release = next(row for row in good.roadmap if row.id == "pilot_app")
    release.start_day -= 1
    assert validate_schedule(good.roadmap) == (4, False)
