from datetime import date
from decimal import Decimal
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb

from app.engine.contracts import JsonObject, RunLimit
from app.engine.live_policy import Price, ScenarioPolicy

Conn = AsyncConnection[DictRow]
ZERO = Decimal(0)


class LiveUnavailable(RunLimit):
    """Stable policy reason for a denied Live operation."""


async def lock_settings(conn: Conn) -> DictRow:
    # Serialize financial mutations across connections with one PostgreSQL row lock.
    # Run-specific mutations acquire the run row first, then this lock.
    settings = await (
        await conn.execute("SELECT * FROM app_settings WHERE singleton FOR UPDATE")
    ).fetchone()
    if settings is None:
        raise LiveUnavailable("live_policy_unavailable")
    return settings


async def authorize(
    conn: Conn,
    settings: DictRow,
    owner: UUID,
    price: Price,
    grant_id: UUID | None = None,
) -> tuple[DictRow, DictRow]:
    if not settings["live_enabled"]:
        raise LiveUnavailable("live_disabled")
    grant = await (
        await conn.execute(
            """
            SELECT g.*, s.expires_at AS session_expires_at
            FROM access_grants g JOIN visitor_sessions s ON s.id = g.session_id
            WHERE s.id = %s AND s.expires_at > clock_timestamp()
              AND (%s::uuid IS NULL OR g.id = %s)
              AND g.expires_at > clock_timestamp() AND g.revoked_at IS NULL
            ORDER BY g.expires_at DESC, g.id LIMIT 1 FOR UPDATE OF g
            """,
            (owner, grant_id, grant_id),
        )
    ).fetchone()
    if grant is None:
        raise LiveUnavailable("grant_unavailable")
    clock = await (
        await conn.execute(
            """
            SELECT checked_at, date_trunc('month', checked_at AT TIME ZONE 'UTC')::date
                AS month FROM (SELECT clock_timestamp() AS checked_at) clock
            """
        )
    ).fetchone()
    assert clock is not None
    checked_at = clock["checked_at"]
    if min(grant["expires_at"], grant["session_expires_at"]) <= checked_at:
        raise LiveUnavailable("grant_unavailable")
    if not price.verified_on(checked_at):
        raise LiveUnavailable("price_unverified")
    return grant, {**settings, **clock}


async def ledger_totals(
    conn: Conn, month: date | None, grant_id: UUID | None = None
) -> DictRow:
    totals = await (
        await conn.execute(
            """
            SELECT
                COALESCE(sum(accounted_usd) FILTER (WHERE month = %(month)s
                    AND usage_state = 'provider_reported'), 0) AS spent,
                COALESCE(sum(accounted_usd) FILTER (WHERE month = %(month)s
                    AND usage_state <> 'provider_reported'), 0) AS unresolved,
                COALESCE(sum(accounted_usd) FILTER (WHERE grant_id = %(grant)s), 0)
                    AS grant_accounted,
                (SELECT COALESCE(sum(remaining_usd) FILTER (WHERE month = %(month)s), 0)
                 FROM budget_reservations
                 WHERE month = %(month)s OR grant_id = %(grant)s) AS reserved,
                (SELECT COALESCE(sum(remaining_usd), 0) FROM budget_reservations
                 WHERE grant_id = %(grant)s) AS grant_reserved
            FROM llm_usage
            WHERE month = %(month)s OR grant_id = %(grant)s
            """,
            {"month": month, "grant": grant_id},
        )
    ).fetchone()
    assert totals is not None
    return totals


async def check_available(
    conn: Conn,
    settings: DictRow,
    grant: DictRow,
    amount: Decimal,
    *,
    moving: Decimal = ZERO,
) -> None:
    totals = await ledger_totals(conn, settings["month"], grant["id"])
    monthly = totals["spent"] + totals["unresolved"] + totals["reserved"]
    granted = totals["grant_accounted"] + totals["grant_reserved"]
    if monthly + amount > settings["monthly_budget_usd"]:
        raise RunLimit("monthly_budget")
    if granted + amount - moving > grant["budget_usd"]:
        raise RunLimit("grant_budget")


async def reserve_new(
    conn: Conn,
    run_id: UUID,
    owner: UUID,
    policy: ScenarioPolicy,
    price: Price,
    settings: DictRow,
) -> Decimal:
    grant, settings = await authorize(conn, settings, owner, price)
    if grant["executions"] >= grant["max_executions"]:
        raise RunLimit("grant_execution_limit")
    if price.reservation(policy) > policy.run_usd:
        raise RunLimit("run_budget")
    await check_available(conn, settings, grant, policy.run_usd)
    await conn.execute(
        """
        INSERT INTO budget_reservations
            (run_id, grant_id, month, run_cap_usd, remaining_usd, call_limit)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            run_id,
            grant["id"],
            settings["month"],
            policy.run_usd,
            policy.run_usd,
            policy.calls,
        ),
    )
    await conn.execute(
        "UPDATE access_grants SET executions = executions + 1 WHERE id = %s",
        (grant["id"],),
    )
    return policy.run_usd


async def held_budget(conn: Conn, run_id: UUID) -> DictRow:
    row = await (
        await conn.execute(
            """
        SELECT b.*,
            (SELECT count(*) FROM llm_usage u WHERE u.run_id = b.run_id) AS calls,
            COALESCE((SELECT sum(accounted_usd) FROM llm_usage u
                      WHERE u.run_id = b.run_id), 0) AS accounted
        FROM budget_reservations b WHERE run_id = %s
        """,
            (run_id,),
        )
    ).fetchone()
    if row is None:
        raise LiveUnavailable("reservation_unavailable")
    return row


async def resume_budget(
    conn: Conn,
    run_id: UUID,
    owner: UUID,
    policy: ScenarioPolicy,
    price: Price,
    settings: DictRow,
) -> Decimal:
    held = await held_budget(conn, run_id)
    grant, settings = await authorize(conn, settings, owner, price, held["grant_id"])
    if held["calls"] >= min(held["call_limit"], policy.calls):
        raise RunLimit("model_call_limit")
    remaining = min(held["run_cap_usd"], policy.run_usd) - held["accounted"]
    if remaining < price.reservation(policy) or held["remaining_usd"] != ZERO:
        raise RunLimit("run_budget")
    await check_available(conn, settings, grant, remaining)
    await conn.execute(
        "UPDATE budget_reservations SET month = %s, remaining_usd = %s "
        "WHERE run_id = %s",
        (settings["month"], remaining, run_id),
    )
    return remaining


async def debit_attempt(
    conn: Conn,
    run_id: UUID,
    policy: ScenarioPolicy,
    price: Price,
    attempt_id: UUID,
) -> tuple[Decimal, bool]:
    run = await (
        await conn.execute(
            "SELECT mode, status, cancel_requested, session_id FROM workflow_runs "
            "WHERE id = %s FOR UPDATE",
            (run_id,),
        )
    ).fetchone()
    if not run or run["mode"] != "live" or run["status"] != "running":
        raise LiveUnavailable("run_not_running")
    if run["cancel_requested"]:
        raise LiveUnavailable("visitor_cancelled")

    settings = await lock_settings(conn)
    held = await held_budget(conn, run_id)
    grant, settings = await authorize(
        conn, settings, run["session_id"], price, held["grant_id"]
    )
    if held["calls"] >= min(held["call_limit"], policy.calls):
        raise RunLimit("model_call_limit")
    amount = price.reservation(policy)
    if amount > held["remaining_usd"] or amount + held["accounted"] > min(
        held["run_cap_usd"], policy.run_usd
    ):
        raise RunLimit("run_budget")

    # Old attempts keep their submission month. Only unspent capacity moves.
    moved = held["month"] != settings["month"]
    if moved:
        await check_available(
            conn, settings, grant, held["remaining_usd"], moving=held["remaining_usd"]
        )
    else:
        await check_available(conn, settings, grant, ZERO)
    await conn.execute(
        """
        UPDATE budget_reservations SET month = %s, remaining_usd = remaining_usd - %s
        WHERE run_id = %s
        """,
        (settings["month"], amount, run_id),
    )
    await conn.execute(
        """
        INSERT INTO llm_usage
            (id, run_id, grant_id, month, model, reserved_usd, accounted_usd, pricing)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            attempt_id,
            run_id,
            grant["id"],
            settings["month"],
            policy.model,
            amount,
            amount,
            Jsonb(price.model_dump(mode="json")),
        ),
    )
    return amount, moved


async def settle_attempt(
    conn: Conn,
    run_id: UUID,
    attempt_id: UUID,
    usage: JsonObject | None,
    cost: Decimal | None,
    *,
    disable: bool,
) -> None:
    await conn.execute(
        "SELECT id FROM workflow_runs WHERE id = %s FOR UPDATE", (run_id,)
    )
    await lock_settings(conn)
    if disable:
        await conn.execute(
            "UPDATE app_settings SET live_enabled = false WHERE singleton"
        )
    row = await (
        await conn.execute(
            """
        UPDATE llm_usage
        SET usage_state = %s, provider_usage = %s,
            accounted_usd = COALESCE(%s, accounted_usd)
        WHERE id = %s AND run_id = %s AND usage_state = 'pending'
        RETURNING reserved_usd, month
        """,
            (
                "uncertain" if cost is None else "provider_reported",
                Jsonb(usage) if usage is not None else None,
                cost,
                attempt_id,
                run_id,
            ),
        )
    ).fetchone()
    if row and cost is not None and cost < row["reserved_usd"]:
        await conn.execute(
            """
            UPDATE budget_reservations SET remaining_usd = remaining_usd + %s
            WHERE run_id = %s AND month = %s AND EXISTS (
                SELECT 1 FROM workflow_runs WHERE id = %s AND status = 'running'
            )
            """,
            (row["reserved_usd"] - cost, run_id, row["month"], run_id),
        )


async def release_budget(conn: Conn, run_id: UUID) -> JsonObject:
    await lock_settings(conn)
    held = await held_budget(conn, run_id)
    await conn.execute(
        "UPDATE budget_reservations SET remaining_usd = 0 WHERE run_id = %s", (run_id,)
    )
    await conn.execute(
        "UPDATE llm_usage SET usage_state = 'uncertain' "
        "WHERE run_id = %s AND usage_state = 'pending'",
        (run_id,),
    )
    totals = await (
        await conn.execute(
            """
        SELECT COALESCE(sum(accounted_usd) FILTER (
                   WHERE usage_state = 'provider_reported'), 0) AS reported,
               COALESCE(sum(accounted_usd) FILTER (
                   WHERE usage_state = 'uncertain'), 0) AS uncertain
        FROM llm_usage WHERE run_id = %s
        """,
            (run_id,),
        )
    ).fetchone()
    assert totals is not None
    return {
        "api_cost_usd": str(totals["reported"]),
        "uncertain_cost_usd": str(totals["uncertain"]),
        "released_usd": str(held["remaining_usd"]),
        "cost_source": "price_estimate",
    }
