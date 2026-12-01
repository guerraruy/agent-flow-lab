from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field

from app.engine.contracts import Contract

ModelID = Literal["gpt-6-luna", "gpt-6-sol"]
Effort = Literal["none", "low", "medium", "high", "xhigh", "max"]
ScenarioID = Literal[
    "customer_support", "product_launch", "quality_review", "project_planner"
]
Money = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=8)]
MILLION = Decimal(1_000_000)


class Price(Contract):
    # USD per million tokens, Standard processing, short context, 30-minute cache.
    input: Money = Decimal("0.10")
    cached_input: Money = Decimal("0.01")
    cache_write: Money = Decimal("0.125")
    output: Money = Decimal("0.50")
    verified_through: date | None = None

    def verified_on(self, checked_at: datetime) -> bool:
        return self.verified_through is not None and (
            self.verified_through >= checked_at.astimezone(UTC).date()
        )

    def reservation(self, policy: ScenarioPolicy) -> Decimal:
        rate = max(self.input, self.cached_input, self.cache_write)
        return (
            policy.input_tokens * rate + policy.output_tokens * self.output
        ) / MILLION


class ScenarioPolicy(Contract):
    model: ModelID = "gpt-6-luna"
    reasoning: Effort = "low"
    input_tokens: int = Field(default=16384, ge=2048, le=32768, strict=True)
    # The Responses API cap includes visible and reasoning tokens.
    output_tokens: int = Field(default=4096, ge=16, le=8192, strict=True)
    calls: int = Field(default=6, ge=1, le=12, strict=True)
    run_usd: Money = Decimal("0.05")


DEFAULTS: dict[ScenarioID, ScenarioPolicy] = {
    "customer_support": ScenarioPolicy(run_usd=Decimal("0.04")),
    "product_launch": ScenarioPolicy(),
    "quality_review": ScenarioPolicy(),
    "project_planner": ScenarioPolicy(calls=12, run_usd=Decimal("0.08")),
}
REFERENCE_PRICES = {
    "gpt-6-luna": Price().model_dump(mode="json"),
    "gpt-6-sol": {
        "input": "2.00",
        "cached_input": "0.20",
        "cache_write": "2.50",
        "output": "10.00",
    },
}


class LivePolicy(Contract):
    scenarios: dict[ScenarioID, dict] = Field(default_factory=dict)
    prices: dict[ModelID, dict] = Field(default_factory=dict)

    def scenario(self, workflow: str) -> ScenarioPolicy:
        default = DEFAULTS[workflow]
        return ScenarioPolicy.model_validate(
            {**default.model_dump(), **self.scenarios.get(workflow, {})}
        )

    def price(self, model: ModelID) -> Price:
        return Price.model_validate(
            {**REFERENCE_PRICES[model], **self.prices.get(model, {})}
        )

    def validate_settings(self) -> None:
        for workflow in DEFAULTS:
            self.scenario(workflow)
        for model in REFERENCE_PRICES:
            self.price(model)
