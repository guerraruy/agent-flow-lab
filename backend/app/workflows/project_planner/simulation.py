from app.workflows.project_planner.contracts import (
    DelegationRequest,
    FinishDecision,
    PlanningContext,
    Reason,
    ResourceFinding,
    ScheduleFinding,
    Specialist,
    SpecialistRequest,
    SupervisorDecision,
    TechnicalFinding,
)


def supervise(value: PlanningContext) -> SupervisorDecision:
    project, findings = value.project, value.findings
    assumptions = value.assumptions
    reference_budget = assumptions.full_scope_labor_eur + assumptions.standard_tools_eur
    urgent_deadline = (
        project.deadline_days
        < assumptions.sequential_days - assumptions.overlap_days // 2
    )

    def send(
        specialist: Specialist, reason: Reason, revision: bool = False
    ) -> SupervisorDecision:
        return SupervisorDecision(
            decision=DelegationRequest(
                action="revise" if revision else "delegate",
                specialist=specialist,
                reason=reason,
            )
        )

    if findings.technical is None:
        if findings.resource is None and project.budget_eur < reference_budget:
            return send("resource_specialist", "budget_priority")
        if findings.schedule is None and urgent_deadline:
            return send("schedule_specialist", "deadline_priority")
        return send("technical_specialist", "define_scope")

    issues = value.assessment.issues if value.assessment else []
    if (
        "over_budget" in issues
        and findings.resource
        and findings.resource.procurement == "standard_tools"
    ):
        return send("resource_specialist", "reduce_overhead", revision=True)
    if findings.technical.scope == "full_scope" and (
        "over_budget" in issues
        or "over_capacity" in issues
        or (
            "past_deadline" in issues
            and findings.schedule
            and findings.schedule.strategy == "parallel_work"
        )
    ):
        return send("technical_specialist", "reduce_scope", revision=True)
    if findings.resource is None:
        return send("resource_specialist", "estimate_resources")
    if findings.schedule is None:
        return send("schedule_specialist", "build_roadmap")
    if "past_deadline" in issues and findings.schedule.strategy == "serial_work":
        return send("schedule_specialist", "overlap_work", revision=True)
    return SupervisorDecision(
        decision=FinishDecision(
            action="finish",
            reason="constraints_unresolved" if issues else "constraints_met",
        )
    )


def technical(value: SpecialistRequest) -> TechnicalFinding:
    return TechnicalFinding(
        scope="core_scope" if value.request.action == "revise" else "full_scope"
    )


def resources(value: SpecialistRequest) -> ResourceFinding:
    project = value.context.project
    return ResourceFinding(
        procurement="shared_tools"
        if value.request.action == "revise"
        or project.budget_eur < value.context.assumptions.full_scope_labor_eur
        else "standard_tools",
        assigned_people=project.team_size,
    )


def scheduling(value: SpecialistRequest) -> ScheduleFinding:
    return ScheduleFinding(
        strategy="parallel_work"
        if value.request.reason in ("deadline_priority", "overlap_work")
        else "serial_work",
    )
