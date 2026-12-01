"""Access requests and owner operations over the existing Live budget ledger."""

from datetime import timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from psycopg.rows import DictRow

from app.persistence.budget import (
    ZERO,
    Conn,
    LiveUnavailable,
    ledger_totals,
    lock_settings,
)

REVIEW_WINDOW = timedelta(hours=48)
RETRY_DELAY = timedelta(minutes=1)
COOLDOWN = timedelta(minutes=10)

SETTINGS = """
    SELECT *, clock_timestamp() AS checked_at,
           date_trunc('month', statement_timestamp() AT TIME ZONE 'UTC')::date AS month
    FROM app_settings WHERE singleton
"""


class AccessConflict(Exception):
    pass


async def settings_snapshot(conn: Conn) -> DictRow:
    settings = await (await conn.execute(SETTINGS)).fetchone()
    if not settings:
        raise LiveUnavailable("live_policy_unavailable")
    return settings


async def latest_request(conn: Conn, owner: UUID) -> DictRow | None:
    return await (
        await conn.execute(
            "SELECT * FROM access_requests WHERE session_id = %s "
            "ORDER BY created_at DESC, id LIMIT 1",
            (owner,),
        )
    ).fetchone()


async def session_grant(conn: Conn, owner: UUID) -> DictRow | None:
    return await (
        await conn.execute(
            """
            SELECT g.*, LEAST(g.expires_at, s.expires_at) AS valid_until
            FROM access_grants g JOIN visitor_sessions s ON g.session_id = s.id
            WHERE g.session_id = %s
            ORDER BY (g.revoked_at IS NULL AND
                LEAST(g.expires_at, s.expires_at) > clock_timestamp()) DESC,
                g.expires_at DESC, g.id
            LIMIT 1
            """,
            (owner,),
        )
    ).fetchone()


async def claim_notification(
    conn: Conn,
    owner: UUID,
    network: str,
    fields: tuple[str, str, str | None] | None,
    run_floor: Decimal,
) -> tuple[DictRow, DictRow]:
    async with conn.transaction():
        await lock_settings(conn)
        settings = await settings_snapshot(conn)
        now = settings["checked_at"]
        request = await latest_request(conn, owner)
        pending = (
            request
            and request["decision"] == "pending"
            and request["review_until"] > now
        )
        if fields is None:
            if not pending or request is None:
                raise AccessConflict("access_retry_unavailable")
            if (
                request["notification"] == "sent"
                or request["notification_attempts"] >= 2
                or now < request["notified_at"] + RETRY_DELAY
            ):
                raise AccessConflict("access_retry_unavailable")
            row = await (
                await conn.execute(
                    """
                    UPDATE access_requests SET notification = 'sending',
                        notification_attempts = notification_attempts + 1,
                        notified_at = %s
                    WHERE id = %s RETURNING *
                    """,
                    (now, request["id"]),
                )
            ).fetchone()
            assert row is not None
            return row, settings
        if pending:
            raise AccessConflict("access_pending")
        grant = await session_grant(conn, owner)
        if (
            grant
            and grant["revoked_at"] is None
            and grant["valid_until"] > now
            and grant["executions"] < grant["max_executions"]
        ):
            funds = await grant_balance(conn, grant)
            if not exhausted(funds["uncommitted_usd"], run_floor):
                raise AccessConflict("access_already_granted")
        if request and now < request["created_at"] + COOLDOWN:
            raise AccessConflict("access_cooldown")
        counts = await (
            await conn.execute(
                """
                SELECT count(*) FILTER (WHERE session_id = %(owner)s) AS daily,
                       count(*) FILTER (WHERE created_at >= %(hour)s
                           AND network_key = %(network)s) AS network,
                       count(*) FILTER (WHERE created_at >= %(hour)s) AS global
                FROM access_requests WHERE created_at >= %(day)s
                """,
                {
                    "owner": owner,
                    "network": network,
                    "hour": now - timedelta(hours=1),
                    "day": now - timedelta(days=1),
                },
            )
        ).fetchone()
        assert counts is not None
        if counts["daily"] >= 3 or counts["network"] >= 8 or counts["global"] >= 30:
            raise AccessConflict("access_rate_limit")
        await conn.execute(
            """
            UPDATE access_requests SET decision = 'expired'
            WHERE session_id = %s AND decision = 'pending' AND review_until <= %s
            """,
            (owner, now),
        )
        row = await (
            await conn.execute(
                """
                INSERT INTO access_requests
                    (id, session_id, network_key, full_name, company, linkedin,
                     created_at, review_until, notified_at)
                SELECT %s, id, %s, %s, %s, %s, %s, LEAST(expires_at, %s), %s
                FROM visitor_sessions WHERE id = %s AND expires_at > %s
                RETURNING access_requests.*
                """,
                (uuid4(), network, *fields, now, now + REVIEW_WINDOW, now, owner, now),
            )
        ).fetchone()
        if row is None:
            raise AccessConflict("session_required")
        return row, settings


async def record_notification(conn: Conn, row: DictRow, sent: bool) -> None:
    await conn.execute(
        """
        UPDATE access_requests SET notification = %s
        WHERE id = %s AND notification_attempts = %s
        """,
        ("sent" if sent else "unconfirmed", row["id"], row["notification_attempts"]),
    )


async def decide(conn: Conn, request_id: UUID, approve: bool) -> DictRow | None:
    async with conn.transaction():
        settings = await lock_settings(conn)
        request = await (
            await conn.execute(
                "SELECT * FROM access_requests WHERE id = %s", (request_id,)
            )
        ).fetchone()
        if request is None or request["decision"] != "pending":
            return request
        now = (await settings_snapshot(conn))["checked_at"]
        grant_id = None
        if request["review_until"] <= now:
            decision = "expired"
        elif not approve:
            decision = "rejected"
        else:
            grant_id = uuid4()
            await conn.execute(
                """
                INSERT INTO access_grants
                    (id, session_id, expires_at, budget_usd, max_executions)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    grant_id,
                    request["session_id"],
                    now + settings["grant_validity"],
                    settings["grant_budget_usd"],
                    settings["grant_executions"],
                ),
            )
            decision = "approved"
        return await (
            await conn.execute(
                "UPDATE access_requests SET decision = %s, grant_id = %s "
                "WHERE id = %s RETURNING *",
                (decision, grant_id, request_id),
            )
        ).fetchone()


async def monthly_balance(conn: Conn, settings: DictRow) -> DictRow:
    totals = await ledger_totals(conn, settings["month"])
    available = settings["monthly_budget_usd"] - (
        totals["spent"] + totals["unresolved"] + totals["reserved"]
    )
    return {**totals, "available": max(ZERO, available)}


async def grant_balance(conn: Conn, grant: DictRow) -> DictRow:
    totals = await ledger_totals(conn, None, grant["id"])
    uncommitted = grant["budget_usd"] - totals["grant_accounted"]
    return {
        "remaining_executions": grant["max_executions"] - grant["executions"],
        "available_usd": max(ZERO, uncommitted - totals["grant_reserved"]),
        "uncommitted_usd": uncommitted,
        "expires_at": grant["valid_until"],
    }


def exhausted(uncommitted: Decimal, run_floor: Decimal) -> bool:
    # Active run reservations can be released. Accounted amounts are authoritative.
    return uncommitted <= ZERO or uncommitted < run_floor


async def set_enabled(conn: Conn, enabled: bool) -> None:
    # Called with the Budget Guard's settings lock held.
    await conn.execute(
        "UPDATE app_settings SET live_enabled = %s WHERE singleton", (enabled,)
    )


async def revoke(conn: Conn, grant_id: UUID) -> bool:
    # Same lock order as reserve_new and debit_attempt.
    return bool(
        (
            await conn.execute(
                "UPDATE access_grants SET revoked_at = "
                "COALESCE(revoked_at, clock_timestamp()) "
                "WHERE id = %s",
                (grant_id,),
            )
        ).rowcount
    )
