from dataclasses import dataclass

from app.workflows.project_planner.contracts import (
    Assessment,
    Budget,
    Findings,
    Issue,
    Milestone,
    Objective,
    PlanningAssumptions,
    ProjectInput,
)

DAILY_RATE_EUR = 380


@dataclass(frozen=True)
class Work:
    id: str
    days: int
    people: int
    dependencies: tuple[str, ...] = ()


@dataclass(frozen=True)
class Brief:
    names: tuple[str, str, str]
    work: tuple[Work, ...]
    tools_eur: int
    shared_tools_eur: int


BRIEFS: dict[Objective, Brief] = {
    "commerce_launch": Brief(
        ("E-commerce launch", "Lancio e-commerce", "Lançamento de e-commerce"),
        (
            Work("define_store", 3, 1),
            Work("build_store", 8, 2, ("define_store",)),
            Work("prepare_catalog", 5, 1, ("define_store",)),
            Work("launch_store", 3, 2, ("build_store", "prepare_catalog")),
            Work("promotions", 6, 2, ("launch_store",)),
        ),
        4200,
        900,
    ),
    "language_app": Brief(
        ("Language-learning app", "App per imparare le lingue", "App de idiomas"),
        (
            Work("design_lessons", 4, 1),
            Work("build_app", 10, 2, ("design_lessons",)),
            Work("write_lessons", 7, 1, ("design_lessons",)),
            Work("pilot_app", 4, 2, ("build_app", "write_lessons")),
            Work("practice_audio", 5, 2, ("pilot_app",)),
        ),
        3200,
        800,
    ),
    "internal_dashboard": Brief(
        ("Internal dashboard", "Dashboard interna", "Painel interno"),
        (
            Work("map_metrics", 2, 1),
            Work("connect_data", 6, 2, ("map_metrics",)),
            Work("design_dashboard", 5, 1, ("map_metrics",)),
            Work("release_dashboard", 3, 2, ("connect_data", "design_dashboard")),
            Work("automate_alerts", 4, 2, ("release_dashboard",)),
        ),
        2400,
        600,
    ),
}


def describe_brief(project: ProjectInput) -> PlanningAssumptions:
    brief = BRIEFS[project.objective]
    work = brief.work
    return PlanningAssumptions(
        full_scope_labor_eur=sum(item.days * item.people for item in work)
        * DAILY_RATE_EUR,
        standard_tools_eur=brief.tools_eur,
        shared_tools_eur=brief.shared_tools_eur,
        sequential_days=sum(item.days for item in work),
        overlap_days=min(work[1].days, work[2].days),
        optional_milestone=work[-1].id,
    )


def work_schedule(
    work: tuple[Work, ...], people: int, parallel: bool
) -> list[Milestone]:
    ends: dict[str, int] = {}
    daily: dict[int, int] = {}
    roadmap: list[Milestone] = []
    # Fixture work is in dependency order. Day intervals are inclusive.
    for item in work:
        earliest = max((ends[key] for key in item.dependencies), default=0) + 1
        if not parallel or item.people > people:
            earliest = max(earliest, max(ends.values(), default=0) + 1)
        while item.people <= people and any(
            daily.get(day, 0) + item.people > people
            for day in range(earliest, earliest + item.days)
        ):
            earliest += 1
        end = earliest + item.days - 1
        ends[item.id] = end
        for day in range(earliest, end + 1):
            daily[day] = daily.get(day, 0) + item.people
        roadmap.append(
            Milestone(
                id=item.id,
                dependencies=list(item.dependencies),
                start_day=earliest,
                end_day=end,
                people=item.people,
            )
        )
    return sorted(roadmap, key=lambda row: row.start_day)


def validate_schedule(roadmap: list[Milestone]) -> tuple[int, bool]:
    ends = {row.id: row.end_day for row in roadmap}
    dependencies_met = all(
        dependency in ends and ends[dependency] < row.start_day
        for row in roadmap
        for dependency in row.dependencies
    )
    duration = max(row.end_day for row in roadmap)
    peak = max(
        sum(row.people for row in roadmap if row.start_day <= day <= row.end_day)
        for day in range(1, duration + 1)
    )
    return peak, dependencies_met


def assess(project: ProjectInput, findings: Findings) -> Assessment:
    brief = BRIEFS[project.objective]
    work = (
        brief.work[:-1]
        if findings.technical and findings.technical.scope == "core_scope"
        else brief.work
        if findings.technical
        else ()
    )
    excluded = [brief.work[-1].id] if work == brief.work[:-1] else []
    resource = findings.resource
    available = (
        min(resource.assigned_people, project.team_size)
        if resource
        else project.team_size
    )
    capacity = available * project.deadline_days
    labor_days = sum(item.days * item.people for item in work)
    issues: list[Issue] = []
    budget = None
    if work and resource:
        labor = labor_days * DAILY_RATE_EUR
        tools = (
            brief.tools_eur
            if resource.procurement == "standard_tools"
            else brief.shared_tools_eur
        )
        budget = Budget(
            labor_eur=labor,
            tools_eur=tools,
            total_eur=labor + tools,
            daily_rate_eur=DAILY_RATE_EUR,
            person_days=labor_days,
        )
        if budget.total_eur > project.budget_eur:
            issues.append("over_budget")

    roadmap = (
        work_schedule(work, available, findings.schedule.strategy == "parallel_work")
        if work and findings.schedule
        else []
    )
    peak, valid = validate_schedule(roadmap) if roadmap else (None, True)
    duration = max((row.end_day for row in roadmap), default=None)
    if duration is not None and duration > project.deadline_days:
        issues.append("past_deadline")
    if (resource and resource.assigned_people > project.team_size) or (
        work
        and (
            labor_days > capacity
            or max(item.people for item in work) > available
            or (peak is not None and peak > available)
        )
    ):
        issues.append("over_capacity")
    if not valid:
        issues.append("dependency_conflict")
    return Assessment(
        issues=issues,
        budget=budget,
        roadmap=roadmap,
        duration_days=duration,
        peak_people=peak,
        capacity_person_days=capacity,
        excluded=excluded,
    )
