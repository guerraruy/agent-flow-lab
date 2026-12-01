from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.engine.contracts import Contract, Locale

Feature = Literal["password_reset", "order_cancellation", "notification_preferences"]
RequirementId = Literal["primary", "secondary", "optional"]
StopReason = Literal["accepted", "iteration_limit", "execution_stopped"]
ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=280)
]
Score = Annotated[int, Field(strict=True, ge=0, le=100)]


class ReviewInput(Contract):
    feature: Feature
    goal: Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)] = ""
    include_optional: bool = Field(default=False, strict=True)
    threshold: Score = 90
    max_iterations: int = Field(default=3, strict=True, ge=1, le=3)


class Requirement(Contract):
    id: RequirementId
    text: ShortText


class AcceptanceCriterion(Contract):
    requirement_id: RequirementId
    given: ShortText
    when: ShortText
    then: ShortText


class FailureCase(Contract):
    id: Literal["failure"]
    condition: ShortText
    expected_behavior: ShortText


class Brief(Contract):
    title: ShortText
    goal: ShortText
    requirements: list[Requirement] = Field(min_length=2, max_length=3)
    examples: list[AcceptanceCriterion] = Field(min_length=2, max_length=3)
    failure_example: FailureCase


class Specification(Contract):
    title: ShortText
    goal: ShortText
    requirements: list[Requirement] = Field(min_length=1, max_length=3)
    acceptance_criteria: list[AcceptanceCriterion] = Field(min_length=1, max_length=3)
    failure_cases: list[FailureCase] = Field(max_length=1)


class Validation(Contract):
    missing_requirements: list[RequirementId]
    missing_criteria: list[RequirementId]
    out_of_scope: list[RequirementId]
    duplicate_ids: list[RequirementId]

    @property
    def passes(self) -> bool:
        return not (
            self.missing_requirements or self.out_of_scope or self.duplicate_ids
        )


class Rubric(Contract):
    coverage: Score
    verifiability: Score
    consistency: Score
    failure_cases: Score
    scope: Score


IssueTarget = Literal["requirement", "criterion", "failure", "scope", "consistency"]


class Issue(Contract):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,47}$")]
    target: IssueTarget
    subject: RequirementId | None = None
    description: ShortText
    feedback: ShortText


class Evaluation(Contract):
    rubric: Rubric
    issues: list[Issue] = Field(max_length=8)

    @property
    def score(self) -> int:
        return round(sum(self.rubric.model_dump().values()) / len(Rubric.model_fields))


class GeneratorRequest(Contract):
    locale: Locale
    brief: Brief
    previous: Specification | None = None
    feedback: list[Issue] = Field(default_factory=list)


class EvaluatorRequest(Contract):
    locale: Locale
    brief: Brief
    specification: Specification
    validation: Validation


class Version(Contract):
    iteration: int
    specification: Specification
    validation: Validation
    evaluation: Evaluation
    score: Score


class ReviewResult(Contract):
    threshold: Score
    max_iterations: int
    stop_reason: StopReason
    recommended_iteration: int
    versions: list[Version] = Field(min_length=1, max_length=3)
