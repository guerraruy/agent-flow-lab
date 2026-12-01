from datetime import UTC, datetime
from uuid import UUID, uuid4

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from app.engine.contracts import (
    ACTIVE_STATUSES,
    EventDetails,
    ExecutionEvent,
    JsonObject,
    Locale,
    Run,
    RunStatus,
)

RUN_COLUMNS = """
    r.id, r.workflow_id, r.mode, r.locale, r.status, r.input, r.result, r.reason,
    r.created_at, r.started_at, r.finished_at, r.cancel_requested
"""
ACTIVE = tuple(sorted(ACTIVE_STATUSES))


class RunLimit(Exception):
    """Contains a stable, public limit reason."""


class ExecutionStore:
    def __init__(self, pool: AsyncConnectionPool[AsyncConnection[DictRow]]) -> None:
        self.pool = pool

    async def session(self, token_hash: str) -> UUID | None:
        async with self.pool.connection() as conn:
            row = await (
                await conn.execute(
                    "SELECT id FROM visitor_sessions "
                    "WHERE token_hash = %s AND expires_at > now()",
                    (token_hash,),
                )
            ).fetchone()
        return row["id"] if row else None

    async def create_session(self, token_hash: str) -> UUID:
        session_id = uuid4()
        async with self.pool.connection() as conn:
            await conn.execute(
                "INSERT INTO visitor_sessions (id, token_hash, expires_at) "
                "VALUES (%s, %s, now() + interval '7 days')",
                (session_id, token_hash),
            )
        return session_id

    async def create_run(
        self,
        owner: UUID,
        network: str,
        workflow: str,
        locale: Locale,
        value: JsonObject,
        *,
        global_active: int,
        session_active: int,
        session_rate: int,
        network_rate: int,
    ) -> Run:
        # The single execution manager serializes admissions through this transaction.
        async with self.pool.connection() as conn, conn.transaction():
            active = await (
                await conn.execute(
                    """
                SELECT count(*) AS total, count(*) FILTER (WHERE session_id = %s) AS own
                FROM workflow_runs WHERE status = ANY(%s)
                """,
                    (owner, list(ACTIVE)),
                )
            ).fetchone()
            assert active is not None
            if active["own"] >= session_active:
                raise RunLimit("session_concurrency")
            if active["total"] >= global_active:
                raise RunLimit("global_concurrency")
            recent = await (
                await conn.execute(
                    """
                SELECT count(*) FILTER (WHERE session_id = %s) AS own,
                       count(*) FILTER (WHERE network_key = %s) AS network
                FROM workflow_runs
                WHERE created_at > now() - interval '1 minute'
                  AND (session_id = %s OR network_key = %s)
                """,
                    (owner, network, owner, network),
                )
            ).fetchone()
            assert recent is not None
            if recent["own"] >= session_rate:
                raise RunLimit("session_rate")
            if recent["network"] >= network_rate:
                raise RunLimit("network_rate")
            row = await (
                await conn.execute(
                    f"""
                INSERT INTO workflow_runs AS r
                    (id, session_id, network_key, workflow_id, locale,
                     mode, status, input)
                VALUES (%s, %s, %s, %s, %s, 'simulation', 'created', %s)
                RETURNING {RUN_COLUMNS}
                """,
                    (uuid4(), owner, network, workflow, locale, Jsonb(value)),
                )
            ).fetchone()
        return Run.model_validate(row)

    async def recent_runs(self, owner: UUID) -> list[Run]:
        async with self.pool.connection() as conn:
            rows = await conn.execute(
                f"""
                SELECT {RUN_COLUMNS} FROM workflow_runs r
                JOIN visitor_sessions s ON s.id = r.session_id
                WHERE s.id = %s AND s.expires_at > now()
                ORDER BY r.created_at DESC, r.id DESC LIMIT 20
                """,
                (owner,),
            )
            return [Run.model_validate(row) async for row in rows]

    @staticmethod
    async def _owned(
        conn: AsyncConnection[DictRow], owner: UUID, run_id: UUID
    ) -> Run | None:
        row = await (
            await conn.execute(
                f"""
            SELECT {RUN_COLUMNS} FROM workflow_runs r
            JOIN visitor_sessions s ON s.id = r.session_id
            WHERE r.id = %s AND s.id = %s AND s.expires_at > now()
            """,
                (run_id, owner),
            )
        ).fetchone()
        return Run.model_validate(row) if row else None

    async def owned_run(self, owner: UUID, run_id: UUID) -> Run | None:
        async with self.pool.connection() as conn:
            return await self._owned(conn, owner, run_id)

    async def event_page(
        self, owner: UUID, run_id: UUID, after: int
    ) -> tuple[Run | None, list[ExecutionEvent]]:
        async with self.pool.connection() as conn:
            # Read status first. A terminal status commits with its event, so the
            # following query can safely drain the stream before it closes.
            run = await self._owned(conn, owner, run_id)
            if run is None:
                return None, []
            rows = await conn.execute(
                """
                SELECT event FROM execution_events WHERE run_id = %s AND sequence > %s
                ORDER BY sequence LIMIT 32
                """,
                (run_id, after),
            )
            return run, [
                ExecutionEvent.model_validate(row["event"]) async for row in rows
            ]

    @staticmethod
    async def _append(
        conn: AsyncConnection[DictRow], run_id: UUID, details: EventDetails
    ) -> None:
        row = await (
            await conn.execute(
                """
            UPDATE workflow_runs SET event_sequence = event_sequence + 1
            WHERE id = %s RETURNING event_sequence
            """,
                (run_id,),
            )
        ).fetchone()
        assert row is not None
        event = ExecutionEvent(
            run_id=run_id,
            sequence=row["event_sequence"],
            timestamp=datetime.now(UTC),
            **details.model_dump(),
        )
        await conn.execute(
            "INSERT INTO execution_events VALUES (%s, %s, %s)",
            (run_id, event.sequence, Jsonb(event.model_dump(mode="json"))),
        )

    async def append(self, run_id: UUID, details: EventDetails) -> None:
        async with self.pool.connection() as conn, conn.transaction():
            await self._append(conn, run_id, details)

    async def start(self, run_id: UUID) -> bool:
        async with self.pool.connection() as conn, conn.transaction():
            cursor = await conn.execute(
                """
                UPDATE workflow_runs SET status = 'running', started_at = now()
                WHERE id = %s AND status = 'created' AND NOT cancel_requested
                """,
                (run_id,),
            )
            if cursor.rowcount == 0:
                return False
            await self._append(
                conn,
                run_id,
                EventDetails(
                    type="workflow.started",
                    component="fastapi",
                    status="running",
                ),
            )
            return True

    async def request_cancel(self, owner: UUID, run_id: UUID) -> Run | None:
        async with self.pool.connection() as conn, conn.transaction():
            row = await (
                await conn.execute(
                    """
                UPDATE workflow_runs r SET cancel_requested = true
                FROM visitor_sessions s
                WHERE r.id = %s AND r.session_id = s.id AND s.id = %s
                  AND s.expires_at > now() AND status = ANY(%s) AND NOT cancel_requested
                RETURNING r.id
                """,
                    (run_id, owner, list(ACTIVE)),
                )
            ).fetchone()
            if row:
                await self._append(
                    conn,
                    run_id,
                    EventDetails(
                        type="workflow.cancel_requested",
                        component="fastapi",
                    ),
                )
            return await self._owned(conn, owner, run_id)

    async def finish(
        self,
        run_id: UUID,
        status: RunStatus,
        *,
        reason: str | None = None,
        result: JsonObject | None = None,
        duration_ms: float | None = None,
    ) -> None:
        async with self.pool.connection() as conn, conn.transaction():
            row = await (
                await conn.execute(
                    "SELECT status, cancel_requested FROM workflow_runs "
                    "WHERE id = %s FOR UPDATE",
                    (run_id,),
                )
            ).fetchone()
            if row is None or row["status"] not in ACTIVE_STATUSES:
                return
            if row["cancel_requested"]:
                status, reason, result = "cancelled", "visitor_cancelled", None
            await conn.execute(
                """
                UPDATE workflow_runs SET status = %s, reason = %s, result = %s,
                    finished_at = now() WHERE id = %s
                """,
                (status, reason, Jsonb(result) if result is not None else None, run_id),
            )
            event_types = {
                "completed": "workflow.completed",
                "failed": "workflow.failed",
                "cancelled": "workflow.cancelled",
                "limit_reached": "workflow.limit_reached",
            }
            await self._append(
                conn,
                run_id,
                EventDetails(
                    type=event_types[status],
                    component="fastapi",
                    status=status,
                    duration_ms=duration_ms,
                    data={"api_cost_usd": "0", "reason": reason},
                ),
            )

    async def recover_orphans(self) -> None:
        async with self.pool.connection() as conn:
            rows = await (
                await conn.execute(
                    "SELECT id FROM workflow_runs WHERE status = ANY(%s)",
                    (list(ACTIVE),),
                )
            ).fetchall()
        for row in rows:
            await self.finish(row["id"], "failed", reason="backend_interrupted")
