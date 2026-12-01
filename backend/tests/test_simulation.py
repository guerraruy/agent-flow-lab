import asyncio
import json
import os
import socket
from collections.abc import Iterator
from threading import Event, Thread
from time import monotonic, sleep
from uuid import uuid4

import httpx2
import psycopg
import pytest
import uvicorn

from app.main import create_app
from app.workflows import customer_support

ORIGIN = "http://127.0.0.1:3000"


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[str, str]]:
    database = os.getenv("AGENTFLOW_TEST_DATABASE_URL")
    if not database:
        pytest.skip("Set AGENTFLOW_TEST_DATABASE_URL to a migrated local test database")
    monkeypatch.setenv("DATABASE_URL", database)
    monkeypatch.setenv("FRONTEND_ORIGINS", ORIGIN)
    monkeypatch.setenv("COOKIE_SECURE", "false")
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
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{listener.getsockname()[1]}"
        server = uvicorn.Server(uvicorn.Config(create_app(), log_level="warning"))
        ready = Event()
        startup = server.startup

        async def signal_startup(sockets=None):
            await startup(sockets=sockets)
            ready.set()

        monkeypatch.setattr(server, "startup", signal_startup)
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            assert ready.wait(8) and server.started
            with psycopg.connect(database) as conn:
                status = conn.execute(
                    "SELECT status, reason FROM workflow_runs WHERE id = %s",
                    (orphan,),
                ).fetchone()
                assert status == ("failed", "backend_interrupted")
            yield url, database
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
        assert replay[-1]["data"]["api_cost_usd"] == "0"
        assert owner.get(stream, params={"after": replay[-1]["sequence"]}).text == ""
        assert run["result"]["outcome"] == "shipped"
        assert run["result"]["message"] == "L’ordine fittizio ORD-1001 è stato spedito."
        assert owner.get("/runs").json()[0]["id"] == run["id"]

        by_type = {event["type"]: event for event in replay}
        assert by_type["database.query.completed"]["duration_ms"] >= 0
        assert (
            by_type["database.query.completed"]["parent_operation_id"]
            == by_type["tool.started"]["operation_id"]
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

        unsupported = start(owner, kind="refund")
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
        assert not any(event["type"] == "database.query.started" for event in tail)
        assert owner.get(cancelled).json()["status"] == "cancelled"
