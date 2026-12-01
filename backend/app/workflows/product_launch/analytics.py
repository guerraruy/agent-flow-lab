import json
from functools import cache
from pathlib import Path
from typing import Literal

from pydantic import Field

from app.engine.contracts import Contract

Product = Literal["language_learning", "productivity", "small_business"]
Branch = Literal["market_analysis", "financial_analysis", "risk_analysis"]


class LaunchInput(Contract):
    product: Product
    price_eur: int = Field(strict=True, ge=1, le=500)
    demand_percent: int = Field(strict=True, ge=0, le=300)
    investment_eur: int = Field(strict=True, ge=0, le=5_000_000)
    monthly_cost_eur: int = Field(strict=True, ge=0, le=500_000)
    risk_demo: Literal["normal", "retry", "partial"] = "normal"


class Segment(Contract):
    benchmark_eur: int
    demand: tuple[int, int, int, int]


class Dataset(Contract):
    variable_cost_eur: int
    segments: tuple[Segment, ...]


@cache
def dataset(product: Product) -> Dataset:
    return Dataset.model_validate(
        json.loads(Path(__file__).with_name("data.json").read_text())[product]
    )


class MarketFacts(Contract):
    comparable_offers: int
    benchmark_eur: int
    top_segment_percent: int
    premium: bool


class Quarter(Contract):
    quarter: int
    demand: int
    revenue_cents: int
    operating_cost_cents: int


class FinancialFacts(Contract):
    currency: Literal["EUR"] = "EUR"
    variable_cost_eur: int
    annual_demand: int
    revenue_cents: int
    operating_cost_cents: int
    operating_margin_percent: float | None
    year_one_net_cents: int
    break_even_demand: int | None
    quarters: list[Quarter]


class SensitivityPoint(Contract):
    demand_change_percent: int
    annual_demand: int
    year_one_net_cents: int


class RiskFacts(Contract):
    product: Product
    optimistic_demand: bool
    high_fixed_commitment: bool


def market_facts(value: LaunchInput) -> MarketFacts:
    import pandas as pd

    segments = dataset(value.product).segments
    comparisons = pd.DataFrame(
        {
            "benchmark": [segment.benchmark_eur for segment in segments],
            "demand": [sum(segment.demand) for segment in segments],
        }
    )
    benchmark = int(comparisons["benchmark"].median())
    return MarketFacts(
        comparable_offers=len(comparisons),
        benchmark_eur=benchmark,
        top_segment_percent=round(
            comparisons["demand"].max() / comparisons["demand"].sum() * 100
        ),
        premium=value.price_eur > benchmark,
    )


def financial_facts(value: LaunchInput) -> FinancialFacts:
    import pandas as pd

    fixture = dataset(value.product)
    segments = pd.DataFrame([segment.demand for segment in fixture.segments])
    quarterly = pd.DataFrame(
        {"demand": segments.sum(axis=0) * value.demand_percent // 100}
    )
    quarterly["revenue_cents"] = quarterly["demand"] * value.price_eur * 100
    quarterly["operating_cost_cents"] = (
        quarterly["demand"] * fixture.variable_cost_eur + value.monthly_cost_eur * 3
    ) * 100
    totals = quarterly.sum()
    revenue = int(totals["revenue_cents"])
    cost = int(totals["operating_cost_cents"])
    investment = value.investment_eur * 100
    contribution = (value.price_eur - fixture.variable_cost_eur) * 100
    fixed = value.monthly_cost_eur * 1200 + investment
    return FinancialFacts(
        variable_cost_eur=fixture.variable_cost_eur,
        annual_demand=int(totals["demand"]),
        revenue_cents=revenue,
        operating_cost_cents=cost,
        operating_margin_percent=round((revenue - cost) * 100 / revenue, 1)
        if revenue
        else None,
        year_one_net_cents=revenue - cost - investment,
        break_even_demand=(fixed + contribution - 1) // contribution
        if contribution > 0
        else None,
        quarters=[
            Quarter(quarter=index, **row)
            for index, row in enumerate(quarterly.to_dict("records"), 1)
        ],
    )


def sensitivity(value: LaunchInput, finance: FinancialFacts) -> list[SensitivityPoint]:
    import numpy as np

    changes = np.array([-20, 0, 20], dtype=np.int64)
    quarterly_demand = np.array([quarter.demand for quarter in finance.quarters])
    demand = (quarterly_demand * (100 + changes[:, None]) // 100).sum(axis=1)
    net = (
        demand * (value.price_eur - finance.variable_cost_eur)
        - value.monthly_cost_eur * 12
        - value.investment_eur
    ) * 100
    return [
        SensitivityPoint(
            demand_change_percent=int(change),
            annual_demand=int(units),
            year_one_net_cents=int(amount),
        )
        for change, units, amount in zip(changes, demand, net, strict=True)
    ]


def risk_facts(value: LaunchInput) -> RiskFacts:
    return RiskFacts(
        product=value.product,
        optimistic_demand=value.demand_percent > 120,
        high_fixed_commitment=value.investment_eur > value.monthly_cost_eur * 12,
    )
