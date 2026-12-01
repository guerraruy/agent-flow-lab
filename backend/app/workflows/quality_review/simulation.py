from collections import Counter

from app.workflows.quality_review.contracts import (
    Brief,
    Evaluation,
    EvaluatorRequest,
    GeneratorRequest,
    Issue,
    IssueTarget,
    RequirementId,
    Rubric,
    Specification,
    Validation,
)
from app.workflows.quality_review.examples import FEEDBACK


async def validate_specification(brief: Brief, spec: Specification) -> Validation:
    expected = {item.id for item in brief.requirements}
    requirements = Counter(item.id for item in spec.requirements)
    criteria = Counter(item.requirement_id for item in spec.acceptance_criteria)
    return Validation(
        missing_requirements=sorted(expected - requirements.keys()),
        missing_criteria=sorted(expected - criteria.keys()),
        out_of_scope=sorted((requirements.keys() | criteria.keys()) - expected),
        duplicate_ids=sorted(
            {
                key
                for counts in (requirements, criteria)
                for key in counts
                if counts[key] > 1
            }
        ),
    )


def generate(request: GeneratorRequest) -> Specification:
    brief, previous = request.brief, request.previous
    if previous is None:
        return Specification(
            title=brief.title,
            goal=brief.goal,
            requirements=brief.requirements,
            acceptance_criteria=brief.examples[:1],
            failure_cases=[],
        )

    # The simulated generator prioritizes the evaluator's first actionable item.
    # An empty or inapplicable request can leave the draft unchanged.
    requirements = {item.id: item for item in brief.requirements}
    examples = {item.requirement_id: item for item in brief.examples}
    for issue in request.feedback:
        subject = issue.subject
        match issue.target:
            case "failure":
                return previous.model_copy(
                    update={"failure_cases": [brief.failure_example]}
                )
            case "requirement" if subject in requirements:
                return previous.model_copy(
                    update={
                        "requirements": [*previous.requirements, requirements[subject]]
                    }
                )
            case "criterion" if subject in examples:
                return previous.model_copy(
                    update={
                        "acceptance_criteria": [
                            *previous.acceptance_criteria,
                            examples[subject],
                        ]
                    }
                )
            case "scope":
                return previous.model_copy(
                    update={
                        "requirements": [
                            item for item in previous.requirements if item.id != subject
                        ],
                        "acceptance_criteria": [
                            item
                            for item in previous.acceptance_criteria
                            if item.requirement_id != subject
                        ],
                    }
                )
            case "consistency":
                return previous.model_copy(
                    update={
                        "requirements": list(
                            {item.id: item for item in previous.requirements}.values()
                        ),
                        "acceptance_criteria": list(
                            {
                                item.requirement_id: item
                                for item in previous.acceptance_criteria
                            }.values()
                        ),
                    }
                )
    return previous


def evaluate(request: EvaluatorRequest) -> Evaluation:
    brief, spec, validation = request.brief, request.specification, request.validation
    count = len(brief.requirements)
    texts = {item.id: item.text for item in brief.requirements}

    def issue(target: IssueTarget, subject: RequirementId | None = None) -> Issue:
        description, feedback = FEEDBACK[request.locale][target]
        detail = texts.get(subject) if subject else brief.failure_example.condition
        if target in {"requirement", "criterion", "failure"}:
            feedback = f"{feedback} — {detail}"
        return Issue(
            id=f"{target}_{subject}" if subject else target,
            target=target,
            subject=subject,
            description=description,
            feedback=feedback,
        )

    return Evaluation(
        rubric=Rubric(
            coverage=round(
                100 * (count - len(validation.missing_requirements)) / count
            ),
            verifiability=round(
                100 * (count - len(validation.missing_criteria)) / count
            ),
            consistency=0 if validation.duplicate_ids else 100,
            failure_cases=100 if spec.failure_cases else 0,
            scope=0 if validation.out_of_scope else 100,
        ),
        issues=[
            *[issue("scope", key) for key in validation.out_of_scope],
            *[issue("consistency", key) for key in validation.duplicate_ids],
            *[issue("requirement", key) for key in validation.missing_requirements],
            *([] if spec.failure_cases else [issue("failure")]),
            *[issue("criterion", key) for key in validation.missing_criteria],
        ][:8],
    )
