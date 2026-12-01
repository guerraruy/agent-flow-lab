from app.workflows.product_launch.analytics import (
    LaunchInput,
    financial_facts,
    sensitivity,
)
from app.workflows.product_launch.graph import PRODUCT_LAUNCH


def test_forecast_and_sensitivity() -> None:
    value = LaunchInput.model_validate(PRODUCT_LAUNCH.metadata.presets[0].input)
    finance = financial_facts(value)
    assert [quarter.demand for quarter in finance.quarters] == [2200, 2600, 3100, 3700]
    assert finance.revenue_cents == 17_400_000
    assert finance.operating_cost_cents == 9_440_000
    assert finance.year_one_net_cents == 4_460_000
    assert finance.break_even_demand == 7546
    assert finance.operating_margin_percent == 45.7
    assert [point.year_one_net_cents for point in sensitivity(value, finance)] == [
        1_908_000,
        4_460_000,
        7_012_000,
    ]
