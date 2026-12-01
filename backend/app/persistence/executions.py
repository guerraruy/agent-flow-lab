import logging
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from time import monotonic
from uuid import UUID, uuid4

from psycopg import AsyncConnection, Error
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool, PoolTimeout, TooManyRequests

from app.engine.contracts import (
    ACTIVE_STATUSES,
    Approval,
    EventDetails,
    ExecutionEvent,
    JsonObject,
    Locale,
    Mode,
    PendingAction,
    RecordedAction,
    Run,
    RunLimit,
    RunStatus,
)
from app.engine.live_policy import Price, ScenarioPolicy
from app.persistence import budget, retention

RUN_COLUMNS = """
    r.id, r.workflow_id, r.mode, r.locale, r.status, r.input, r.result, r.reason,
    r.created_at, r.started_at, r.finished_at, r.cancel_requested,
    r.event_sequence AS revision,
    CASE WHEN r.status = 'awaiting_approval' THEN r.pending_action END AS pending_action
"""
ACTIVE = tuple(sorted(ACTIVE_STATUSES))


class ApprovalConflict(Exception):
    pass


class ExecutionStore:
    def __init__(self, pool: AsyncConnectionPool[AsyncConnection[DictRow]]) -> None:
        self.pool = pool
        self._next_prune = 0.0

    async def maintain_retention(self) -> None:
        now = monotonic()
        if now < self._next_prune:
            return
        self._next_prune = now + retention.INTERVAL_SECONDS
        try:
            async with self.pool.connection() as conn:
                await retention.prune(conn)
        except Error, PoolTimeout, TooManyRequests:
            logging.getLogger(__name__).exception("Visitor data cleanup failed")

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

    @staticmethod
    async def _check_capacity(
        conn: AsyncConnection[DictRow],
        owner: UUID,
        global_active: int,
        session_active: int,
    ) -> None:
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
        live: tuple[ScenarioPolicy, Price] | None = None,
    ) -> Run:
        # The single execution manager serializes admissions through this transaction.
        async with self.pool.connection() as conn, conn.transaction():
            settings = await budget.lock_settings(conn) if live else None
            await self._check_capacity(conn, owner, global_active, session_active)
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
                VALUES (%s, %s, %s, %s, %s, %s, 'created', %s)
                RETURNING {RUN_COLUMNS}
                """,
                    (
                        uuid4(),
                        owner,
                        network,
                        workflow,
                        locale,
                        "live" if live else "simulation",
                        Jsonb(value),
                    ),
                )
            ).fetchone()
            run = Run.model_validate(row)
            if live and settings:
                amount = await budget.reserve_new(conn, run.id, owner, *live, settings)
                await self._reserved(conn, run.id, amount)
                run = await self._owned(conn, owner, run.id)
                assert run is not None
        return run

    @classmethod
    async def _reserved(
        cls,
        conn: budget.Conn,
        run_id: UUID,
        amount: Decimal,
    ) -> None:
        await cls._append(
            conn,
            run_id,
            EventDetails(
                type="budget.reserved",
                component="postgresql",
                data={"reserved_usd": str(amount), "usage_source": "reservation"},
            ),
        )

    async def recent_runs(
        self, owner: UUID, workflow_id: str | None = None
    ) -> list[Run]:
        async with self.pool.connection() as conn:
            rows = await conn.execute(
                f"""
                SELECT {RUN_COLUMNS} FROM workflow_runs r
                JOIN visitor_sessions s ON s.id = r.session_id
                WHERE s.id = %s AND s.expires_at > now()
                  AND (%s::text IS NULL OR r.workflow_id = %s)
                ORDER BY
                    CASE WHEN %s::text IS NOT NULL AND
                        r.status IN ('awaiting_approval', 'created', 'running')
                        THEN 0 ELSE 1 END,
                    r.created_at DESC, r.id DESC LIMIT 20
                """,
                (owner, workflow_id, workflow_id, workflow_id),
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
            WHERE id = %s RETURNING event_sequence, mode
            """,
                (run_id,),
            )
        ).fetchone()
        assert row is not None
        event = ExecutionEvent(
            run_id=run_id,
            sequence=row["event_sequence"],
            timestamp=datetime.now(UTC),
            mode=row["mode"],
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

    async def resume(
        self,
        owner: UUID,
        run_id: UUID,
        approval: Approval,
        *,
        global_active: int,
        session_active: int,
        live_settings: Callable[[str], tuple[ScenarioPolicy, Price]] | None = None,
    ) -> Run | None:
        async with self.pool.connection() as conn, conn.transaction():
            # Serialize claim/cancel for this run, even on repeated submissions.
            row = await (
                await conn.execute(
                    """
                    SELECT r.status, r.pending_action, r.mode, r.workflow_id
                    FROM workflow_runs r
                    JOIN visitor_sessions s ON s.id = r.session_id
                    WHERE r.id = %s AND s.id = %s AND s.expires_at > now()
                    FOR UPDATE OF r
                    """,
                    (run_id, owner),
                )
            ).fetchone()
            if row is None:
                return None
            if row["status"] != "awaiting_approval" or (
                PendingAction.model_validate(row["pending_action"]).id
                != approval.action_id
            ):
                raise ApprovalConflict
            settings = (
                await budget.lock_settings(conn) if row["mode"] == "live" else None
            )
            await self._check_capacity(conn, owner, global_active, session_active)
            if settings:
                if live_settings is None:
                    raise budget.LiveUnavailable("live_unconfigured")
                amount = await budget.resume_budget(
                    conn, run_id, owner, *live_settings(row["workflow_id"]), settings
                )
                await self._reserved(conn, run_id, amount)
            await conn.execute(
                "UPDATE workflow_runs SET status = 'running', approval_decision = %s "
                "WHERE id = %s",
                (approval.decision, run_id),
            )
            await self._append(
                conn,
                run_id,
                EventDetails(
                    type="workflow.resumed",
                    component="fastapi",
                    status="running",
                    data=approval.model_dump(mode="json"),
                ),
            )
            return await self._owned(conn, owner, run_id)

    async def record_action(
        self, run_id: UUID, action: PendingAction
    ) -> RecordedAction:
        value = action.model_dump(mode="json")
        async with self.pool.connection() as conn, conn.transaction():
            run = await (
                await conn.execute(
                    """
                    SELECT status, pending_action, approval_decision, cancel_requested
                    FROM workflow_runs WHERE id = %s FOR UPDATE
                    """,
                    (run_id,),
                )
            ).fetchone()
            if (
                run is None
                or run["status"] != "running"
                or run["cancel_requested"]
                or run["approval_decision"] != "approve"
                or run["pending_action"] != value
            ):
                raise ApprovalConflict
            await conn.execute(
                """
                INSERT INTO simulated_actions (run_id, action_id, action)
                VALUES (%s, %s, %s) ON CONFLICT (run_id) DO NOTHING
                """,
                (run_id, action.id, Jsonb(value)),
            )
            record = await (
                await conn.execute(
                    "SELECT action, recorded_at FROM simulated_actions "
                    "WHERE run_id = %s",
                    (run_id,),
                )
            ).fetchone()
            if record is None or record["action"] != value:
                raise ApprovalConflict
            return RecordedAction.model_validate(
                {**value, "recorded_at": record["recorded_at"]}
            )

    async def request_cancel(self, owner: UUID, run_id: UUID) -> Run | None:
        async with self.pool.connection() as conn, conn.transaction():
            run = await self._owned(conn, owner, run_id)
            if run is None:
                return None
            await conn.execute(
                "SELECT id FROM workflow_runs WHERE id = %s FOR UPDATE", (run_id,)
            )
            row = await (
                await conn.execute(
                    """
                UPDATE workflow_runs r SET cancel_requested = true,
                    status = CASE WHEN r.status = 'awaiting_approval'
                                  THEN 'cancelled' ELSE r.status END,
                    reason = CASE WHEN r.status = 'awaiting_approval'
                                  THEN 'visitor_cancelled' ELSE r.reason END,
                    finished_at = CASE WHEN r.status = 'awaiting_approval'
                                       THEN now() ELSE r.finished_at END
                FROM visitor_sessions s
                WHERE r.id = %s AND r.session_id = s.id AND s.id = %s
                  AND s.expires_at > now() AND status = ANY(%s) AND NOT cancel_requested
                  AND NOT EXISTS (
                      SELECT 1 FROM simulated_actions a WHERE a.run_id = r.id
                  )
                RETURNING r.status, r.active_duration_ms
                """,
                    (run_id, owner, [*ACTIVE, "awaiting_approval"]),
                )
            ).fetchone()
            if row:
                cancelled = row["status"] == "cancelled"
                cost = (
                    await self._release_cost(conn, run_id, run.mode)
                    if cancelled
                    else {}
                )
                await self._append(
                    conn,
                    run_id,
                    EventDetails(
                        type="workflow.cancelled"
                        if cancelled
                        else "workflow.cancel_requested",
                        component="fastapi",
                        status="cancelled" if cancelled else None,
                        duration_ms=row["active_duration_ms"] if cancelled else None,
                        data={**cost, "reason": "visitor_cancelled"}
                        if cancelled
                        else {},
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
        cancel_result: JsonObject | None = None,
        duration_ms: float | None = None,
        pending: PendingAction | None = None,
    ) -> None:
        async with self.pool.connection() as conn, conn.transaction():
            row = await (
                await conn.execute(
                    "SELECT status, cancel_requested, active_duration_ms, mode "
                    "FROM workflow_runs WHERE id = %s FOR UPDATE",
                    (run_id,),
                )
            ).fetchone()
            if row is None or row["status"] not in ACTIVE_STATUSES:
                return
            if row["cancel_requested"]:
                status, reason, result = "cancelled", "visitor_cancelled", cancel_result
            paused = status == "awaiting_approval"
            duration = row["active_duration_ms"] + (duration_ms or 0)
            await conn.execute(
                """
                UPDATE workflow_runs SET status = %s, reason = %s, result = %s,
                    finished_at = CASE WHEN %s THEN NULL ELSE now() END,
                    pending_action = COALESCE(%s, pending_action),
                    active_duration_ms = %s WHERE id = %s
                """,
                (
                    status,
                    reason,
                    Jsonb(result) if result is not None else None,
                    paused,
                    Jsonb(pending.model_dump(mode="json"))
                    if paused and pending
                    else None,
                    duration,
                    run_id,
                ),
            )
            event_types = {
                "awaiting_approval": "workflow.interrupted",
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
                    duration_ms=duration if duration_ms is not None else None,
                    data={
                        **await self._release_cost(conn, run_id, row["mode"]),
                        "reason": reason,
                    },
                ),
            )

    @staticmethod
    async def _release_cost(conn: budget.Conn, run_id: UUID, mode: Mode) -> JsonObject:
        if mode == "live":
            return await budget.release_budget(conn, run_id)
        return {"api_cost_usd": "0", "usage_source": "simulation"}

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
