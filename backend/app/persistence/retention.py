"""Bounded cleanup of visitor data, independent of financial accounting."""

from psycopg import sql

from app.persistence.budget import Conn

BATCH_SIZE = 200
INTERVAL_SECONDS = 3600


async def prune(conn: Conn) -> None:
    async with conn.transaction():
        # Lock only the selected run rows. Resume/finish already lock those
        # rows, and any approval with a valid owner session remains protected.
        runs = await (
            await conn.execute(
                """
                SELECT r.id FROM workflow_runs r
                JOIN visitor_sessions s ON s.id = r.session_id
                WHERE r.status IN ('completed', 'failed', 'cancelled',
                                   'limit_reached', 'awaiting_approval')
                  AND COALESCE(r.finished_at, r.created_at) < now() - interval '7 days'
                  AND (r.status <> 'awaiting_approval' OR s.expires_at <= now())
                  AND NOT EXISTS (
                      SELECT 1 FROM budget_reservations b
                      WHERE b.run_id = r.id AND b.remaining_usd > 0
                  )
                  AND NOT EXISTS (
                      SELECT 1 FROM llm_usage u
                      WHERE u.run_id = r.id AND u.usage_state = 'pending'
                  )
                ORDER BY COALESCE(r.finished_at, r.created_at)
                LIMIT %s FOR UPDATE OF r SKIP LOCKED
                """,
                (BATCH_SIZE,),
            )
        ).fetchall()
        if runs:
            run_ids = [row["id"] for row in runs]
            thread_ids = [str(run_id) for run_id in run_ids]
            # Mirror the saver’s thread deletion in this transaction so an
            # interrupted cleanup cannot leave orphaned checkpoint payloads.
            for table in ("checkpoint_writes", "checkpoint_blobs", "checkpoints"):
                await conn.execute(
                    sql.SQL("DELETE FROM {} WHERE thread_id = ANY(%s)").format(
                        sql.Identifier(table)
                    ),
                    (thread_ids,),
                )
            await conn.execute(
                "DELETE FROM workflow_runs WHERE id = ANY(%s)", (run_ids,)
            )

    async with conn.transaction():
        await conn.execute(
            """
            DELETE FROM access_requests WHERE id IN (
                SELECT id FROM access_requests
                WHERE created_at < now() - interval '7 days' AND review_until <= now()
                ORDER BY created_at LIMIT %s FOR UPDATE SKIP LOCKED
            )
            """,
            (BATCH_SIZE,),
        )
        await conn.execute(
            """
            DELETE FROM visitor_sessions WHERE id IN (
                SELECT s.id FROM visitor_sessions s
                WHERE s.expires_at < now() - interval '1 day'
                  AND NOT EXISTS (
                      SELECT 1 FROM workflow_runs r WHERE r.session_id = s.id
                  )
                  AND NOT EXISTS (
                      SELECT 1 FROM access_requests a WHERE a.session_id = s.id
                  )
                  AND NOT EXISTS (
                      SELECT 1 FROM access_grants g WHERE g.session_id = s.id
                  )
                ORDER BY s.expires_at LIMIT %s FOR UPDATE SKIP LOCKED
            )
            """,
            (BATCH_SIZE,),
        )
