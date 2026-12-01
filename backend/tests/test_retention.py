import asyncio
from decimal import Decimal
from uuid import uuid4

import psycopg
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from psycopg.rows import dict_row
from test_simulation import database as database

from app.persistence.budget import ledger_totals
from app.persistence.retention import prune


def test_prune_preserves_resumable_runs_and_accounting(database: str) -> None:
    async def check() -> None:
        async with await psycopg.AsyncConnection.connect(
            database, autocommit=True, row_factory=dict_row
        ) as conn:
            await AsyncPostgresSaver(conn).setup()
            async with conn.transaction(force_rollback=True):
                expired, current, unused = uuid4(), uuid4(), uuid4()
                grant = uuid4()
                old_run, active_run, paused_run, abandoned_run, held_run = [
                    uuid4() for _ in range(5)
                ]
                for owner, offset in ((expired, -2), (current, 2), (unused, -2)):
                    await conn.execute(
                        "INSERT INTO visitor_sessions VALUES "
                        "(%s, %s, now() + make_interval(days => %s))",
                        (owner, owner.hex, offset),
                    )
                for run, owner, mode, state in (
                    (old_run, expired, "live", "completed"),
                    (active_run, expired, "simulation", "running"),
                    (paused_run, current, "simulation", "awaiting_approval"),
                    (abandoned_run, expired, "simulation", "awaiting_approval"),
                    (held_run, expired, "live", "failed"),
                ):
                    await conn.execute(
                        """
                        INSERT INTO workflow_runs
                            (id, session_id, network_key, workflow_id, locale,
                             mode, status, input, created_at, finished_at)
                        VALUES (%s, %s, 'retention', 'customer_support', 'en',
                                %s, %s, '{}', now() - interval '8 days',
                                CASE WHEN %s IN ('completed', 'failed')
                                     THEN now() - interval '8 days' END)
                        """,
                        (run, owner, mode, state, state),
                    )
                    await conn.execute(
                        "INSERT INTO execution_events VALUES (%s, 1, '{}')", (run,)
                    )
                    await conn.execute(
                        "INSERT INTO checkpoints "
                        "(thread_id, checkpoint_id, checkpoint) "
                        "VALUES (%s, 'checkpoint', '{}')",
                        (str(run),),
                    )
                await conn.execute(
                    "INSERT INTO checkpoint_blobs (thread_id, channel, version, type) "
                    "VALUES (%s, 'state', '1', 'json')",
                    (str(old_run),),
                )
                await conn.execute(
                    "INSERT INTO checkpoint_writes "
                    "(thread_id, checkpoint_id, task_id, idx, channel, blob) "
                    "VALUES (%s, 'checkpoint', 'task', 0, 'state', %s)",
                    (str(old_run), b"state"),
                )
                await conn.execute(
                    "INSERT INTO simulated_actions (run_id, action_id, action) "
                    "VALUES (%s, %s, '{}')",
                    (old_run, uuid4()),
                )
                await conn.execute(
                    """
                    INSERT INTO access_grants
                        (id, session_id, expires_at, revoked_at, budget_usd,
                         max_executions, executions)
                    VALUES (%s, %s, now() - interval '1 day', now(), 0.25, 5, 2)
                    """,
                    (grant, expired),
                )
                request = uuid4()
                await conn.execute(
                    """
                    INSERT INTO access_requests
                        (id, session_id, network_key, full_name, company, linkedin,
                         created_at, review_until, decision, grant_id)
                    VALUES (%s, %s, 'retention', 'Demo Visitor', 'Demo Company',
                            'https://www.linkedin.com/in/demo',
                            now() - interval '8 days', now() - interval '6 days',
                            'approved', %s)
                    """,
                    (request, expired, grant),
                )
                for run, held in ((old_run, Decimal("0")), (held_run, Decimal("0.04"))):
                    await conn.execute(
                        """
                        INSERT INTO budget_reservations
                        VALUES (%s, %s, CURRENT_DATE, 0.04, %s, 6)
                        """,
                        (run, grant, held),
                    )
                for state in ("provider_reported", "uncertain"):
                    await conn.execute(
                        """
                        INSERT INTO llm_usage
                            (id, run_id, grant_id, month, model, reserved_usd,
                             accounted_usd, usage_state, pricing)
                        VALUES (%s, %s, %s, CURRENT_DATE, 'test-model', 0.01,
                                0.01, %s, '{}')
                        """,
                        (uuid4(), old_run, grant, state),
                    )
                month = (
                    await (
                        await conn.execute("SELECT CURRENT_DATE AS month")
                    ).fetchone()
                )["month"]
                balance = await ledger_totals(conn, month, grant)
                assert balance["spent"] == balance["unresolved"] == Decimal("0.01")
                assert balance["grant_reserved"] == Decimal("0.04")

                await prune(conn)
                await prune(conn)

                expected = {active_run, paused_run, held_run}
                for table, field in (
                    ("workflow_runs", "id"),
                    ("execution_events", "run_id"),
                    ("checkpoints", "thread_id"),
                ):
                    all_runs = [
                        old_run,
                        active_run,
                        paused_run,
                        abandoned_run,
                        held_run,
                    ]
                    ids = (
                        [str(run) for run in all_runs]
                        if field == "thread_id"
                        else all_runs
                    )
                    rows = await (
                        await conn.execute(
                            f"SELECT {field} FROM {table} WHERE {field} = ANY(%s)",
                            (ids,),
                        )
                    ).fetchall()
                    assert {str(row[field]) for row in rows} == {
                        str(run) for run in expected
                    }
                for table in ("checkpoint_blobs", "checkpoint_writes"):
                    leftovers = await conn.execute(
                        f"SELECT 1 FROM {table} WHERE thread_id = %s", (str(old_run),)
                    )
                    assert await leftovers.fetchone() is None
                for table, field, value in (
                    ("simulated_actions", "run_id", old_run),
                    ("access_requests", "id", request),
                    ("visitor_sessions", "id", unused),
                ):
                    leftovers = await conn.execute(
                        f"SELECT 1 FROM {table} WHERE {field} = %s", (value,)
                    )
                    assert await leftovers.fetchone() is None
                assert await ledger_totals(conn, month, grant) == balance
                saved_grant = await (
                    await conn.execute(
                        "SELECT * FROM access_grants WHERE id = %s", (grant,)
                    )
                ).fetchone()
                assert saved_grant["executions"] == 2
                assert saved_grant["revoked_at"] is not None

    asyncio.run(check())
