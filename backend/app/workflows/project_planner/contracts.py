from typing import Annotated, Literal

from pydantic import Field

from app.engine.contracts import Contract

Objective = Literal["commerce_launch", "language_app", "internal_dashboard"]
Specialist = Literal[
    "technical_specialist", "resource_specialist", "schedule_specialist"
]
SPECIALISTS: tuple[Specialist, ...] = (
    "technical_specialist",
    "resource_specialist",
    "schedule_specialist",
)
Issue = Literal["over_budget", "past_deadline", "over_capacity", "dependency_conflict"]
Reason = Literal[
    "budget_priority",
    "deadline_priority",
    "define_scope",
    "estimate_resources",
    "build_roadmap",
    "reduce_scope",
    "reduce_overhead",
    "overlap_work",
    "constraints_met",
    "constraints_unresolved",
    "findings_missing",
]
Stop = Literal[
    "plan_ready",
    "unresolved_constraints",
    "incomplete_findings",
    "delegation_limit",
    "revision_limit",
    "execution_stopped",
]
Scope = Literal["full_scope", "core_scope"]
Procurement = Literal["standard_tools", "shared_tools"]
Strategy = Literal["serial_work", "parallel_work"]


class ProjectInput(Contract):
    objective: Objective
    budget_eur: int = Field(strict=True, ge=500, le=150_000)
    deadline_days: int = Field(strict=True, ge=3, le=90)
    team_size: int = Field(strict=True, ge=1, le=12)


class DelegationRequest(Contract):
    action: Literal["delegate", "revise"]
    specialist: Specialist
    reason: Reason


class FinishDecision(Contract):
    action: Literal["finish"]
    reason: Reason


class SupervisorDecision(Contract):
    decision: Annotated[
        DelegationRequest | FinishDecision, Field(discriminator="action")
    ]


class TechnicalFinding(Contract):
    scope: Scope


class ResourceFinding(Contract):
    procurement: Procurement
    assigned_people: int = Field(strict=True, ge=1, le=12)


class ScheduleFinding(Contract):
    strategy: Strategy


class Findings(Contract):
    technical: TechnicalFinding | None = None
    resource: ResourceFinding | None = None
    schedule: ScheduleFinding | None = None


class Milestone(Contract):
    id: str
    dependencies: list[str]
    start_day: int
    end_day: int
    people: int


class Budget(Contract):
    labor_eur: int
    tools_eur: int
    total_eur: int
    daily_rate_eur: int
    person_days: int


class Assessment(Contract):
    issues: list[Issue]
    budget: Budget | None
    roadmap: list[Milestone]
    duration_days: int | None
    peak_people: int | None
    capacity_person_days: int | None
    excluded: list[str]


class DelegationRecord(Contract):
    number: int
    request: DelegationRequest
    finding: Scope | Procurement | Strategy
    assigned_people: int | None = None
    issues: list[Issue]


class PlanningAssumptions(Contract):
    full_scope_labor_eur: int
    standard_tools_eur: int
    shared_tools_eur: int
    sequential_days: int
    overlap_days: int
    optional_milestone: str


class PlanningContext(Contract):
    project: ProjectInput
    assumptions: PlanningAssumptions
    findings: Findings
    assessment: Assessment | None = None
    history: list[DelegationRecord] = Field(default_factory=list)


class SpecialistRequest(Contract):
    context: PlanningContext
    request: DelegationRequest


class ProjectPlan(Contract):
    project: ProjectInput
    findings: Findings
    assessment: Assessment | None
    feasibility: Literal["feasible", "infeasible", "partial"]
    stop_reason: Stop
    history: list[DelegationRecord]
