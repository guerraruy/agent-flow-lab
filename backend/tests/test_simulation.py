import asyncio
import json
import os
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from threading import Event, Thread
from time import monotonic, sleep
from uuid import uuid4

import httpx2
import psycopg
import pytest
import uvicorn

from app.api.runs import visitor_event
from app.engine.contracts import ExecutionEvent
from app.main import create_app
from app.workflows import customer_support

ORIGIN = "http://127.0.0.1:3000"


def test_visitor_event_keeps_usage_without_accounting_fields() -> None:
    event = ExecutionEvent(
        run_id=uuid4(),
        sequence=7,
        timestamp=datetime.now(UTC),
        mode="live",
        type="model.completed",
        component="openai",
        data={
            "input_tokens": 40,
            "output_tokens": 10,
            "total_tokens": 50,
            "usage_source": "provider_reported",
            "api_cost_usd": "0.001",
            "uncertain_cost_usd": None,
            "cost_source": "price_estimate",
        },
    )
    public = visitor_event(event)
    assert public.sequence == event.sequence
    assert public.data == {
        "input_tokens": 40,
        "output_tokens": 10,
        "total_tokens": 50,
        "usage_source": "provider_reported",
    }
    assert event.data["api_cost_usd"] == "0.001"


@pytest.fixture
def database(monkeypatch: pytest.MonkeyPatch) -> str:
    database = os.getenv("AGENTFLOW_TEST_DATABASE_URL")
    if not database:
        pytest.skip("Set AGENTFLOW_TEST_DATABASE_URL to a migrated local test database")
    monkeypatch.setenv("DATABASE_URL", database)
    monkeypatch.setenv("FRONTEND_ORIGINS", ORIGIN)
    monkeypatch.setenv("COOKIE_SECURE", "false")
    return database


@pytest.fixture
def api(database: str) -> Iterator[tuple[str, str]]:
    orphan, orphan_owner = uuid4(), uuid4()
    with psycopg.connect(database) as conn:
        conn.execute(
            "INSERT INTO visitor_sessions (id, token_hash, expires_at) "
            "VALUES (%s, %s, now() + interval '1 minute')",
            (orphan_owner, uuid4().hex),
        )
        conn.execute(
            """
            INSERT INTO workflow_runs
                (id, session_id, network_key, workflow_id, locale, mode, status, input)
            VALUES (%s, %s, 'test', 'customer_support', 'en',
                    'simulation', 'running', '{}')
            """,
            (orphan, orphan_owner),
        )
    with serve() as url:
        with psycopg.connect(database) as conn:
            status = conn.execute(
                "SELECT status, reason FROM workflow_runs WHERE id = %s",
                (orphan,),
            ).fetchone()
            assert status == ("failed", "backend_interrupted")
        yield url, database


@contextmanager
def serve() -> Iterator[str]:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(create_app(), log_level="warning"))
        ready = Event()
        startup = server.startup

        async def signal_startup(sockets=None):
            await startup(sockets=sockets)
            ready.set()

        server.startup = signal_startup
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            assert ready.wait(8) and server.started
            yield url
        finally:
            server.should_exit = True
            worker.join(timeout=8)
            assert not worker.is_alive()


def events(response: httpx2.Response) -> Iterator[dict]:
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    for line in response.iter_lines():
        if line.startswith("id: "):
            sequence = int(line.removeprefix("id: "))
        elif line.startswith("data: "):
            event = json.loads(line.removeprefix("data: "))
            assert event["sequence"] == sequence
            yield event


def payload(order_id: str = "ORD-1001", request_type: str = "order_status") -> dict:
    return {
        "workflow_id": "customer_support",
        "locale": "it",
        "input": {"order_id": order_id, "request_type": request_type},
    }


def start(
    client: httpx2.Client,
    order_id: str = "ORD-1001",
    kind: str = "order_status",
) -> str:
    response = client.post("/runs", json=payload(order_id, kind))
    assert response.status_code == 202, response.text
    return "/runs/" + response.json()["id"]


def test_postgres_simulation(
    api: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    url, database = api
    entered = {order: Event() for order in ("ORD-1001", "ORD-1002")}
    release = {order: Event() for order in entered}
    get_order = customer_support.get_order

    async def gated_lookup(context, order_id):
        if order_id in entered:
            entered[order_id].set()
            assert await asyncio.to_thread(release[order_id].wait, 6)
        return await get_order(context, order_id)

    monkeypatch.setattr(customer_support, "get_order", gated_lookup)
    with (
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}, timeout=8) as owner,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}, timeout=8) as stranger,
    ):
        assert owner.get("/workflows").json()[0]["id"] == "customer_support"
        assert owner.post("/runs", json=payload()).status_code == 401
        denied = owner.post("/session", headers={"Origin": "https://other.invalid"})
        assert denied.status_code == 403
        session = owner.post("/session")
        assert session.status_code == 204
        assert session.headers["access-control-allow-origin"] == ORIGIN
        assert "HttpOnly" in session.headers["set-cookie"]
        assert stranger.post("/session").status_code == 204
        assert (
            owner.post("/runs", json={**payload(), "mode": "live"}).status_code == 403
        )

        path = start(owner)
        stream = path + "/events"
        assert entered["ORD-1001"].wait(5)
        with owner.stream("GET", stream) as response:
            first = next(events(response))
            assert first["type"] == "workflow.started"
        assert owner.get(path).json()["status"] == "running"
        limited = owner.post("/runs", json=payload())
        assert (limited.status_code, limited.json()["reason"]) == (
            429,
            "session_concurrency",
        )
        assert stranger.get("/runs").json() == []
        assert stranger.get(path).status_code == 404
        assert stranger.get(stream).status_code == 404
        assert stranger.post(path + "/cancel").status_code == 404

        release["ORD-1001"].set()
        deadline = monotonic() + 5
        while (run := owner.get(path).json())["status"] == "running":
            assert monotonic() < deadline
            sleep(0.02)
        assert run["status"] == "completed"
        with owner.stream("GET", stream, headers={"Last-Event-ID": "1"}) as response:
            replay = list(events(response))
        assert [event["sequence"] for event in replay] == list(
            range(2, len(replay) + 2)
        )
        assert replay[-1]["type"] == "workflow.completed"
        assert "api_cost_usd" not in replay[-1]["data"]
        assert owner.get(stream, params={"after": replay[-1]["sequence"]}).text == ""
        assert run["result"]["outcome"] == "shipped"
        assert run["result"]["message"] == "L’ordine fittizio ORD-1001 è stato spedito."
        assert owner.get("/runs").json()[0]["id"] == run["id"]

        by_type = {event["type"]: event for event in replay}
        assert by_type["database.query.completed"]["duration_ms"] >= 0
        assert (
            by_type["database.query.completed"]["parent_operation_id"]
            == by_type["mcp.tool.started"]["operation_id"]
        )
        assert by_type["state.updated"]["data"]["changes"]["result"] == run["result"]
        with psycopg.connect(database) as conn:
            checkpoint = conn.execute(
                "SELECT 1 FROM checkpoints WHERE thread_id = %s AND checkpoint_id = %s",
                (run["id"], by_type["checkpoint.saved"]["data"]["checkpoint_id"]),
            ).fetchone()
            assert checkpoint == (1,)
            count = conn.execute(
                "SELECT count(*) FROM execution_events WHERE run_id = %s",
                (run["id"],),
            ).fetchone()
            assert count == (len(replay) + 1,)

        missing = start(owner, "ORD-9999", "delivery_status")
        with owner.stream("GET", missing + "/events") as response:
            assert list(events(response))[-1]["type"] == "workflow.completed"
        assert owner.get(missing).json()["result"]["outcome"] == "order_not_found"

        unsupported = start(owner, kind="other")
        with owner.stream("GET", unsupported + "/events") as response:
            alternate = list(events(response))
        assert owner.get(unsupported).json()["result"]["outcome"] == "unsupported"
        assert any(
            event["type"] == "route.selected" and event["data"]["target"] == "respond"
            for event in alternate
        )
        assert not any(event["type"].startswith("tool.") for event in alternate)

        cancelled = start(owner, "ORD-1002")
        assert entered["ORD-1002"].wait(5)
        assert owner.post(cancelled + "/cancel").json()["cancel_requested"]
        release["ORD-1002"].set()
        with owner.stream("GET", cancelled + "/events") as response:
            tail = list(events(response))
        assert tail[-1]["type"] == "workflow.cancelled"
        assert not any(event["node_id"] == "respond" for event in tail)
        assert not any(event["type"] == "database.query.completed" for event in tail)
        assert owner.get(cancelled).json()["status"] == "cancelled"


def settled(client: httpx2.Client, path: str) -> dict:
    deadline = monotonic() + 6
    while monotonic() < deadline:
        run = client.get(path).json()
        if run["status"] not in {"created", "running"}:
            return run
        sleep(0.02)
    pytest.fail("The run did not reach a pause or terminal state")


def test_support_approval_survives_restart(database: str) -> None:
    with serve() as url, httpx2.Client(base_url=url, timeout=8) as owner:
        assert owner.post("/session").status_code == 204
        path = start(owner, "ORD-1003", "refund")
        with owner.stream("GET", path + "/events") as response:
            received = []
            for event in events(response):
                received.append(event)
                if event["type"] == "workflow.interrupted":
                    break
        pause = settled(owner, path)
        assert pause["status"] == "awaiting_approval"
        action = pause["pending_action"]
        assert (action["action"], action["amount_cents"]) == ("refund", 8990)
        assert received[-1]["type"] == "workflow.interrupted"
        assert {
            e["data"]["operation"]
            for e in received
            if e["type"] == "mcp.tool.completed"
        } == {"get_order", "get_shipment", "get_payment_status"}
        assert any(e["type"] == "node.interrupted" for e in received)
        cookies = owner.cookies

    with (
        serve() as url,
        httpx2.Client(base_url=url, timeout=8, cookies=cookies) as owner,
        httpx2.Client(base_url=url, timeout=8) as stranger,
    ):
        assert owner.get(path).json()["pending_action"] == action
        assert owner.get("/runs").json()[0]["id"] == pause["id"]
        assert stranger.post("/session").status_code == 204
        command = {"action_id": action["id"], "decision": "approve"}
        assert stranger.get(path).status_code == 404
        assert stranger.post(path + "/resume", json=command).status_code == 404
        assert (
            owner.post(
                path + "/resume", json={**command, "action_id": str(uuid4())}
            ).status_code
            == 409
        )
        assert (
            owner.post(
                path + "/resume", json={**command, "amount_cents": 1}
            ).status_code
            == 422
        )
        assert owner.post(path + "/resume", json=command).status_code == 202
        assert owner.post(path + "/resume", json=command).status_code == 409
        result = settled(owner, path)
        assert result["status"] == "completed"
        assert result["result"]["approval"] == "approve"
        assert result["result"]["transaction"]["id"] == action["id"]
        with owner.stream(
            "GET", path + "/events", params={"after": pause["revision"]}
        ) as response:
            tail = list(events(response))
        assert tail[0]["type"] == "workflow.resumed"
        assert tail[-1]["type"] == "workflow.completed"
        assert not any(e["type"].startswith("mcp.tool.") for e in tail)

        cancellation = start(owner, "ORD-1002", "cancellation")
        pending = settled(owner, cancellation)["pending_action"]
        assert pending["action"] == "cancel_order"
        rejection = {"action_id": pending["id"], "decision": "reject"}
        assert owner.post(cancellation + "/resume", json=rejection).status_code == 202
        rejected = settled(owner, cancellation)["result"]
        assert rejected["outcome"] == "rejected" and rejected["transaction"] is None

        expired = payload("ORD-1003", "refund")
        expired["input"]["age_days"] = 31
        run = owner.post("/runs", json=expired)
        assert run.status_code == 202
        ineligible = settled(owner, "/runs/" + run.json()["id"])
        assert ineligible["pending_action"] is None
        assert ineligible["result"]["policy"] == "return_window_expired"

        with psycopg.connect(database) as conn:
            rows = conn.execute(
                "SELECT action_id FROM simulated_actions WHERE run_id IN (%s, %s, %s)",
                (pause["id"], cancellation.rsplit("/", 1)[-1], ineligible["id"]),
            ).fetchall()
            assert [str(row[0]) for row in rows] == [action["id"]]
            assert conn.execute(
                "SELECT age_days FROM orders WHERE order_id = 'ORD-1003'"
            ).fetchone() == (7,)


def test_product_launch_parallel_and_partial(database: str) -> None:
    with (
        serve() as url,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}, timeout=15) as client,
    ):
        assert client.post("/session").status_code == 204
        catalogue = client.get("/workflows").json()
        launch = next(entry for entry in catalogue if entry["id"] == "product_launch")
        value = launch["presets"][0]["input"]

        def launch_run(**edits) -> tuple[dict, list[dict]]:
            response = client.post(
                "/runs", json={"workflow_id": launch["id"], "input": {**value, **edits}}
            )
            assert response.status_code == 202, response.text
            path = f"/runs/{response.json()['id']}"
            with client.stream("GET", f"{path}/events") as response:
                observed = list(events(response))
            run = client.get(path).json()
            assert run["status"] == "completed", run
            return run["result"], observed

        baseline, observed = launch_run()
        branches = {"market_analysis", "financial_analysis", "risk_analysis"}
        starts = {
            event["node_id"]: event
            for event in observed
            if event["type"] == "node.started"
        }
        finishes = {
            event["node_id"]: event
            for event in observed
            if event["type"] == "node.completed"
        }
        assert max(starts[key]["timestamp"] for key in branches) < min(
            finishes[key]["timestamp"] for key in branches
        )
        assert (
            max(finishes[key]["sequence"] for key in branches)
            < (starts["aggregate_analysis"]["sequence"])
        )
        assert baseline["missing"] == []
        assert baseline["recommendation"] == "go"
        assert {"pandas", "numpy", "python_tools"} <= {
            event["component"]
            for event in observed
            if event["type"] == "tool.completed"
        }
        assert any(event["type"] == "checkpoint.saved" for event in observed)

        changed, _ = launch_run(demand_percent=50)
        assert changed["recommendation"] == "no_go"
        assert changed["reports"]["financial_analysis"]["facts"][
            "year_one_net_cents"
        ] == (-1_920_000)

        partial, observed = launch_run(risk_demo="partial")
        assert partial["recommendation"] == "insufficient"
        assert partial["missing"] == ["risk_analysis"]
        assert partial["reports"]["risk_analysis"] is None
        for branch in branches - {"risk_analysis"}:
            assert partial["reports"][branch] == baseline["reports"][branch]
        assert sum(event["type"] == "retry.scheduled" for event in observed) == 1
        assert [
            event["data"]["arguments"]["attempt"]
            for event in observed
            if event["node_id"] == "risk_analysis" and event["type"] == "tool.started"
        ] == [1, 2]
        assert any(
            event["type"] == "node.failed" and event["node_id"] == "risk_analysis"
            for event in observed
        )


def test_quality_review_feedback_and_iteration_limit(database: str) -> None:
    with (
        serve() as url,
        httpx2.Client(base_url=url, headers={"Origin": ORIGIN}, timeout=15) as client,
    ):
        assert client.post("/session").status_code == 204
        scenario = next(
            workflow
            for workflow in client.get("/workflows").json()
            if workflow["id"] == "quality_review"
        )
        preset = scenario["presets"][0]["input"]

        def review(**edits) -> tuple[dict, list[dict]]:
            response = client.post(
                "/runs",
                json={"workflow_id": scenario["id"], "input": {**preset, **edits}},
            )
            assert response.status_code == 202, response.text
            path = f"/runs/{response.json()['id']}"
            with client.stream("GET", f"{path}/events") as response:
                observed = list(events(response))
            return client.get(path).json(), observed

        accepted, observed = review()
        assert accepted["status"] == "completed", accepted
        assert accepted["result"]["stop_reason"] == "accepted"
        first, second = accepted["result"]["versions"]
        assert first["score"] == 70 and second["score"] == 90
        assert first["specification"]["failure_cases"] == []
        assert second["specification"]["failure_cases"][0]["id"] == "failure"
        assert [issue["id"] for issue in second["evaluation"]["issues"]] == [
            "criterion_secondary"
        ]

        drafts = [
            event["data"]["input"]
            for event in observed
            if event["type"] == "model.started"
            and event["node_id"] == "generate_specification"
        ]
        assert len(drafts) == 2
        assert drafts[1]["previous"] == first["specification"]
        assert drafts[1]["feedback"] == first["evaluation"]["issues"]
        assert any(
            event["type"] == "route.selected"
            and event["node_id"] == "evaluate_specification"
            and event["data"]["target"] == "generate_specification"
            and event["data"]["iteration"] == 1
            for event in observed
        )

        goal = "Recover access from a shared device."
        limited, observed = review(
            goal=goal, include_optional=True, threshold=100, max_iterations=2
        )
        assert limited["status"] == "limit_reached", limited
        assert (
            limited["reason"] == limited["result"]["stop_reason"] == "iteration_limit"
        )
        assert observed[-1]["type"] == "workflow.limit_reached"
        assert sum(event["type"] == "model.started" for event in observed) == 4
        assert limited["result"]["threshold"] == 100
        assert limited["result"]["recommended_iteration"] == 2
        version = limited["result"]["versions"][-1]
        assert version["score"] == 87
        assert version["specification"]["goal"] == goal
        assert version["specification"]["requirements"][-1]["id"] == "optional"
