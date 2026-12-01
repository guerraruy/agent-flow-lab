import asyncio
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import httpx2
import psycopg
import pytest
from openai import AsyncOpenAI
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool
from test_simulation import ORIGIN, payload, serve
from test_simulation import database as database

from app.api.runs import COOKIE, fingerprint
from app.engine.contracts import Run, RunLimit
from app.engine.live_policy import LivePolicy, Price
from app.integrations.openai_model import ProtectedOpenAI
from app.persistence import budget
from app.persistence.executions import ExecutionStore
from app.workflows.project_planner import contracts as planner
from app.workflows.project_planner import simulation as planner_fixtures
from app.workflows.quality_review import contracts as review
from app.workflows.quality_review import simulation as review_fixtures

USAGE = {
    "input_tokens": 150,
    "input_tokens_details": {"cached_tokens": 20, "cache_write_tokens": 10},
    "output_tokens": 40,
    "output_tokens_details": {"reasoning_tokens": 15},
    "total_tokens": 190,
}
COST = Decimal("0.00003345")
LIVE_REFUND = {**payload("ORD-1003", "refund"), "mode": "live"}


def policy(workflow="customer_support", **scenario) -> LivePolicy:
    return LivePolicy(
        prices={
            "gpt-6-luna": {
                "verified_through": datetime.now(UTC).date() + timedelta(days=1)
            }
        },
        scenarios={workflow: scenario},
    )


def grant(conn, owner, **overrides) -> UUID:
    options = {
        "id": uuid4(),
        "owner": owner,
        "expires": None,
        "revoked": None,
        "amount": None,
        "runs": None,
        **overrides,
    }
    conn.execute(
        """
        INSERT INTO access_grants
            (id, session_id, expires_at, revoked_at, budget_usd, max_executions)
        SELECT %(id)s, %(owner)s, COALESCE(%(expires)s, now() + grant_validity),
               %(revoked)s, COALESCE(%(amount)s, grant_budget_usd),
               COALESCE(%(runs)s, grant_executions) FROM app_settings WHERE singleton
        """,
        options,
    )
    return options["id"]


def grant_for_browser(database, browser, **options) -> UUID:
    assert browser.post("/session").status_code == 204
    with psycopg.connect(database) as conn:
        owner = conn.execute(
            "SELECT id FROM visitor_sessions WHERE token_hash = %s",
            (fingerprint(browser.cookies[COOKIE]),),
        ).fetchone()[0]
        return grant(conn, owner, **options)


@pytest.fixture
def settings(database):
    """The isolated test database is the only place where Live is switched on."""
    with psycopg.connect(database) as conn:
        original = conn.execute(
            "SELECT live_enabled, monthly_budget_usd FROM app_settings"
        ).fetchone()
    try:
        yield
    finally:
        with psycopg.connect(database) as conn:
            conn.execute(
                "UPDATE app_settings SET live_enabled = %s, monthly_budget_usd = %s",
                original,
            )


def enable(database, enabled=True) -> None:
    with psycopg.connect(database) as conn:
        conn.execute("UPDATE app_settings SET live_enabled = %s", (enabled,))


def structured_fixture(name: str, raw_input: str) -> dict:
    match name:
        case "classify_request":
            return {"action": "get_order"}
        case "compose_reply":
            return {"message": "Il rimborso dimostrativo è stato registrato."}
        case (
            "interpret_market"
            | "interpret_finance"
            | "interpret_risks"
            | "summarize_launch"
        ):
            return {"findings": ["Valutazione dimostrativa."]}
        case "draft_specification":
            output = review_fixtures.generate(
                review.GeneratorRequest.model_validate_json(raw_input)
            )
        case "judge_specification":
            output = review_fixtures.evaluate(
                review.EvaluatorRequest.model_validate_json(raw_input)
            )
        case "select_planning_action":
            output = planner_fixtures.supervise(
                planner.PlanningContext.model_validate_json(raw_input)
            )
        case "propose_project_scope":
            output = planner_fixtures.technical(
                planner.SpecialistRequest.model_validate_json(raw_input)
            )
        case "allocate_project_resources":
            output = planner_fixtures.resources(
                planner.SpecialistRequest.model_validate_json(raw_input)
            )
        case "choose_schedule_strategy":
            output = planner_fixtures.scheduling(
                planner.SpecialistRequest.model_validate_json(raw_input)
            )
        case _:
            raise AssertionError(name)
    return output.model_dump(mode="json")


def mock_responses(
    monkeypatch, live_policy, requests, *, transient=False, limits=False, on_retry=None
):
    async def transport(request: httpx2.Request) -> httpx2.Response:
        assert request.url.path == "/v1/responses"
        body = json.loads(request.content)
        assert body["model"] == "gpt-6-luna"
        assert body["reasoning"] == {"effort": "low"}
        assert body["service_tier"] == "default"
        assert body["store"] is False
        assert "Italian" in body["instructions"]
        requests.append(body)
        if transient:
            if on_retry:
                on_retry()
            return httpx2.Response(503, json={"error": {"message": "provider details"}})
        if "tools" in body:
            (tool,) = body["tools"]
            assert tool["name"] == "select_read_tools" and tool["strict"]
            output = [
                {
                    "type": "function_call",
                    "name": tool["name"],
                    "call_id": "call_mock",
                    "arguments": '{"shipment":true,"payment":true}',
                    "status": "completed",
                }
            ]
        else:
            assert body["text"]["format"]["strict"]
            name = body["text"]["format"]["name"]
            value = structured_fixture(name, body["input"])
            output = [
                {
                    "type": "message",
                    "id": "message_mock",
                    "role": "assistant",
                    "status": "completed",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(value),
                            "annotations": [],
                        }
                    ],
                }
            ]
        return httpx2.Response(
            200,
            json={
                "id": "response_mock",
                "object": "response",
                "model": body["model"],
                "created_at": 1,
                "service_tier": "default",
                "output": output,
                "status": "incomplete" if limits else "completed",
                "incomplete_details": {"reason": "max_output_tokens"}
                if limits
                else None,
                "usage": USAGE,
            },
        )

    def build(store):
        client = AsyncOpenAI(
            api_key="fixture-only",
            base_url="https://mock.invalid/v1",
            max_retries=0,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(transport)),
        )
        return ProtectedOpenAI(client, store, live_policy)

    monkeypatch.setattr(ProtectedOpenAI, "from_env", staticmethod(build))


def await_status(browser, run_id, expected):
    async def read():
        async with asyncio.timeout(7):
            while True:
                result = await asyncio.to_thread(browser.get, f"/runs/{run_id}")
                run = result.json()
                if run["status"] not in {"created", "running"}:
                    assert run["status"] == expected, run
                    return run
                await asyncio.sleep(0.03)

    return asyncio.run(read())


def test_mocked_live_workflows_and_support_resume(database, settings, monkeypatch):
    requests = []
    mock_responses(monkeypatch, policy(), requests)
    enable(database, False)
    with (
        serve() as url,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}) as owner,
    ):
        grant_id = grant_for_browser(database, owner)
        assert owner.post("/runs", json=LIVE_REFUND).json()["reason"] == "live_disabled"
        enable(database)
        with httpx2.Client(base_url=url, headers={"Origin": ORIGIN}) as stranger:
            assert stranger.post("/session").status_code == 204
            denied = stranger.post("/runs", json=LIVE_REFUND)
            assert denied.status_code == 403
            assert denied.json()["reason"] == "grant_unavailable"
        assert not requests

        simulation = owner.post("/runs", json=payload()).json()
        await_status(owner, simulation["id"], "completed")
        assert not requests

        started = owner.post("/runs", json=LIVE_REFUND)
        assert started.status_code == 202, started.text
        run_id = started.json()["id"]
        paused = await_status(owner, run_id, "awaiting_approval")
        action = {"action_id": paused["pending_action"]["id"], "decision": "approve"}
        assert paused["pending_action"]["amount_cents"] == 8990
        assert len(requests) == 2
        cookies = owner.cookies

    with psycopg.connect(database) as conn:
        assert conn.execute(
            "SELECT remaining_usd FROM budget_reservations WHERE run_id = %s", (run_id,)
        ).fetchone() == (0,)
        conn.execute(
            """
            UPDATE llm_usage SET month =
                (date_trunc('month', now() AT TIME ZONE 'UTC')
                    - interval '1 month')::date
            WHERE run_id = %s
            """,
            (run_id,),
        )
        conn.execute(
            """
            UPDATE budget_reservations SET month =
                (date_trunc('month', now() AT TIME ZONE 'UTC')
                    - interval '1 month')::date
            WHERE run_id = %s
            """,
            (run_id,),
        )
        conn.execute(
            "UPDATE access_grants SET revoked_at = now() WHERE id = %s", (grant_id,)
        )
    with (
        serve() as url,
        httpx2.Client(
            base_url=url, headers={"Origin": ORIGIN}, cookies=cookies
        ) as owner,
    ):
        denied = owner.post(f"/runs/{run_id}/resume", json=action)
        assert (
            denied.status_code == 403 and denied.json()["reason"] == "grant_unavailable"
        )
        assert len(requests) == 2
        with psycopg.connect(database) as conn:
            conn.execute(
                "UPDATE access_grants SET revoked_at = NULL WHERE id = %s", (grant_id,)
            )
        assert owner.post(f"/runs/{run_id}/resume", json=action).status_code == 202
        result = await_status(owner, run_id, "completed")
        assert result["mode"] == "live" and result["result"]["outcome"] == "recorded"
        assert (
            result["result"]["message"]
            == "Il rimborso dimostrativo è stato registrato."
        )
        assert len(requests) == 3

        for scenario in owner.get("/workflows").json():
            if scenario["id"] == "customer_support":
                continue
            started = owner.post(
                "/runs",
                json={
                    "workflow_id": scenario["id"],
                    "mode": "live",
                    "locale": "it",
                    "input": scenario["presets"][0]["input"],
                },
            )
            assert started.status_code == 202, started.text
            result = await_status(owner, started.json()["id"], "completed")
            assert result["mode"] == "live" and result["result"]

    with psycopg.connect(database) as conn:
        assert conn.execute(
            "SELECT executions FROM access_grants WHERE id = %s", (grant_id,)
        ).fetchone() == (4,)  # Three other workflows and one Support execution.
        months = conn.execute(
            "SELECT month, sum(accounted_usd) FROM llm_usage "
            "WHERE run_id = %s GROUP BY month ORDER BY month",
            (run_id,),
        ).fetchall()
        assert [cost for _, cost in months] == [2 * COST, COST]
        assert conn.execute(
            "SELECT sum(accounted_usd) FROM llm_usage WHERE run_id = %s",
            (run_id,),
        ).fetchone() == (3 * COST,)
        observed = [
            row[0]
            for row in conn.execute(
                "SELECT event FROM execution_events WHERE run_id = %s "
                "ORDER BY sequence",
                (run_id,),
            )
        ]
    model_events = [e for e in observed if e["type"] == "model.completed"]
    assert len(model_events) == 3 and all(
        e["mode"] == "live"
        and e["component"] == "openai"
        and e["data"]["reasoning_tokens"] == 15
        and e["duration_ms"] >= 0
        for e in model_events
    )


@pytest.mark.parametrize(
    ("case", "expected", "outbound", "accounted"),
    [
        ("retry", "model_call_limit", 1, Decimal("0.004096")),
        ("disabled_retry", "live_disabled", 1, Decimal("0.004096")),
        ("input", "model_input_limit", 0, Decimal(0)),
        ("output", "model_output_limit", 1, COST),
    ],
)
def test_attempt_limits(
    database, settings, monkeypatch, case, expected, outbound, accounted
):
    requests = []
    config = (
        policy(calls=1)
        if case == "retry"
        else (
            policy("quality_review", input_tokens=2048) if case == "input" else policy()
        )
    )
    mock_responses(
        monkeypatch,
        config,
        requests,
        transient=case in {"retry", "disabled_retry"},
        limits=case == "output",
        on_retry=(lambda: enable(database, False))
        if case == "disabled_retry"
        else None,
    )
    enable(database)
    with (
        serve() as url,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}) as browser,
    ):
        grant_for_browser(database, browser)
        command = (
            LIVE_REFUND
            if case != "input"
            else {
                "workflow_id": "quality_review",
                "mode": "live",
                "locale": "it",
                "input": {"feature": "password_reset"},
            }
        )
        started = browser.post("/runs", json=command)
        assert started.status_code == 202, started.text
        run_id = started.json()["id"]
        result = await_status(browser, run_id, "limit_reached")
        assert result["reason"] == expected
        assert len(requests) == outbound
    with psycopg.connect(database) as conn:
        assert conn.execute(
            "SELECT remaining_usd FROM budget_reservations WHERE run_id = %s", (run_id,)
        ).fetchone() == (0,)
        attempts = conn.execute(
            "SELECT usage_state, accounted_usd FROM llm_usage WHERE run_id = %s",
            (run_id,),
        ).fetchall()
        assert attempts == (
            [
                (
                    "uncertain"
                    if case in {"retry", "disabled_retry"}
                    else "provider_reported",
                    accounted,
                )
            ]
            if outbound
            else []
        )


def test_atomic_reservations_and_orphan_recovery(database, settings):
    async def check() -> None:
        async with AsyncConnectionPool(
            database,
            open=False,
            min_size=1,
            max_size=3,
            kwargs={"row_factory": dict_row, "autocommit": True},
        ) as pool:
            store = ExecutionStore(pool)
            config = policy()
            choices = (config.scenario("customer_support"), config.price("gpt-6-luna"))

            async def submit(owner: UUID, live=choices) -> Run:
                return await store.create_run(
                    owner,
                    "test-live",
                    "customer_support",
                    "it",
                    {},
                    global_active=4,
                    session_active=2,
                    session_rate=20,
                    network_rate=100,
                    live=live,
                )

            owners = [await store.create_session(uuid4().hex) for _ in range(3)]
            today = datetime.now(UTC).date()
            with psycopg.connect(database) as conn:
                conn.execute(
                    """
                    UPDATE app_settings SET live_enabled = true, monthly_budget_usd =
                        0.04 + COALESCE((SELECT sum(accounted_usd)
                        FROM llm_usage WHERE month = %s), 0)
                    """,
                    (today.replace(day=1),),
                )
                for owner in owners[:2]:
                    grant(conn, owner, runs=1)
                expired = grant(
                    conn, owners[2], expires=datetime.now(UTC) - timedelta(seconds=1)
                )
            with pytest.raises(budget.LiveUnavailable, match="grant_unavailable"):
                await submit(owners[2])
            with pytest.raises(budget.LiveUnavailable, match="price_unverified"):
                await submit(owners[0], (choices[0], Price()))
            outcomes = await asyncio.gather(
                *(submit(owner) for owner in owners[:2]),
                return_exceptions=True,
            )
            (winner,) = (item for item in outcomes if isinstance(item, Run))
            (loser,) = (item for item in outcomes if isinstance(item, RunLimit))
            assert str(loser) == "monthly_budget"
            assert await store.start(winner.id)
            async with pool.connection() as conn, conn.transaction():
                # This represents an unresolved in-flight request after process loss.
                reserved, _ = await budget.debit_attempt(
                    conn, winner.id, *choices, uuid4()
                )
            await store.recover_orphans()
            with psycopg.connect(database) as conn:
                assert conn.execute(
                    "SELECT usage_state, accounted_usd FROM llm_usage "
                    "WHERE run_id = %s",
                    (winner.id,),
                ).fetchone() == ("uncertain", reserved)
                conn.execute("UPDATE app_settings SET monthly_budget_usd = 5")
                conn.execute(
                    "UPDATE access_grants SET expires_at = now() + interval '1 hour', "
                    "budget_usd = 0.01 WHERE id = %s",
                    (expired,),
                )
            with pytest.raises(RunLimit, match="grant_budget"):
                await submit(owners[2])
            winning_owner = owners[outcomes.index(winner)]
            with pytest.raises(RunLimit, match="grant_execution_limit"):
                await submit(winning_owner)

    asyncio.run(check())
