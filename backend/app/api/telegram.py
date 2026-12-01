import re
from datetime import UTC
from hmac import compare_digest
from html import escape
from uuid import UUID

from fastapi import APIRouter, Request, Response
from psycopg.rows import DictRow
from pydantic import BaseModel, Field, ValidationError

from app.api.access import request_text
from app.api.runs import Engine, read_json
from app.engine.manager import ExecutionManager
from app.integrations.telegram import Notifier, TelegramSettings
from app.persistence import access
from app.persistence.budget import Conn, LiveUnavailable, lock_settings

router = APIRouter()
DECISION = re.compile(r"(approve|reject):([0-9a-f]{32})")
REVOCATION = re.compile(r"/revoke ([0-9a-f]{32})")
COMMANDS = {"/status", "/usage", "/requests", "/access", "/enable", "/disable"}


class Identity(BaseModel):
    id: int = Field(strict=True)


class Chat(Identity):
    type: str


class Message(BaseModel):
    message_id: int = Field(gt=0, strict=True)
    date: int = Field(ge=0, strict=True)
    chat: Chat
    sender: Identity | None = Field(default=None, alias="from")
    text: str | None = None


class Callback(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    sender: Identity = Field(alias="from")
    message: Message | None = None
    data: str | None = Field(default=None, max_length=64)


class Update(BaseModel):
    update_id: int = Field(ge=0, le=2**63 - 1, strict=True)
    message: Message | None = None
    callback_query: Callback | None = None


def is_owner(config: TelegramSettings, chat: Chat, sender: Identity | None) -> bool:
    return (
        chat.type == "private"
        and chat.id == config.chat
        and sender is not None
        and sender.id == config.owner
    )


async def handle_callback(
    manager: ExecutionManager,
    callback: Callback,
    bot: Notifier,
    config: TelegramSettings,
) -> int:
    message = callback.message
    if not message or not is_owner(config, message.chat, callback.sender):
        return 403
    match = DECISION.fullmatch(callback.data or "")
    if not match:
        await bot.call(
            "answerCallbackQuery",
            callback_query_id=callback.id,
            text="Unknown access action.",
        )
        return 200
    async with manager.store.pool.connection() as conn:
        row = await access.decide(conn, UUID(hex=match[2]), match[1] == "approve")
    if row is None:
        await bot.call(
            "answerCallbackQuery",
            callback_query_id=callback.id,
            text="This request is unavailable.",
        )
        return 200
    decision = row["decision"].capitalize()
    final = f"{request_text(row)}\n\nDecision: {decision}"
    if grant_id := row["grant_id"]:
        final += f"\n/revoke <code>{grant_id.hex}</code>"
    await bot.call("answerCallbackQuery", callback_query_id=callback.id, text=decision)
    edited = await bot.call(
        "editMessageText",
        chat_id=config.chat,
        message_id=message.message_id,
        text=final,
        parse_mode="HTML",
        link_preview_options={"is_disabled": True},
        reply_markup={"inline_keyboard": []},
    )
    # Return a retryable failure if Telegram has not confirmed the message edit.
    return 200 if edited else 502


def enable_blocker(manager: ExecutionManager, settings: DictRow) -> str | None:
    if manager.live is None:
        return "OpenAI and a valid server-side Live policy are required."
    if min(settings["monthly_budget_usd"], settings["grant_budget_usd"]) <= 0:
        return "Set positive monthly and individual budget limits."
    caps = []
    for workflow in manager.scenarios:
        policy, price = manager.live.settings(workflow)
        caps.append(policy.run_usd)
        if not price.verified_on(settings["checked_at"]):
            return f"Current verified pricing is required for {policy.model}."
        if price.reservation(policy) > policy.run_usd:
            return f"The configured run cap for {workflow} cannot cover one attempt."
    if caps and min(caps) > min(
        settings["monthly_budget_usd"], settings["grant_budget_usd"]
    ):
        return "The configured budgets cannot cover any workflow run."
    return None


async def query_command(conn: Conn, manager: ExecutionManager, command: str) -> str:
    settings = await access.settings_snapshot(conn)
    if command == "/status":
        counts = await (
            await conn.execute("""
            SELECT (SELECT count(*) FROM access_requests
                    WHERE decision = 'pending' AND review_until > now()) AS pending,
                   (SELECT count(*) FROM workflow_runs
                    WHERE status IN ('created', 'running')) AS running
        """)
        ).fetchone()
        assert counts is not None
        switch = "enabled" if settings["live_enabled"] else "disabled"
        blocker = enable_blocker(manager, settings)
        return (
            f"Live switch: {switch}\n"
            f"Provider configuration: {blocker or 'ready'}\n"
            f"Running workflows: {counts['running']}\n"
            f"Pending access requests: {counts['pending']}"
        )
    if command == "/usage":
        summary = await access.monthly_balance(conn, settings)
        return (
            f"{settings['month']:%Y-%m} UTC · USD\n"
            f"Estimated spend: {summary['spent']:f}\n"
            f"Pending or unresolved charges: {summary['unresolved']:f}\n"
            f"Outstanding run reservations: {summary['reserved']:f}\n"
            f"Available: {summary['available']:f} of {settings['monthly_budget_usd']:f}"
        )
    if command == "/requests":
        rows = await (
            await conn.execute("""
            SELECT * FROM access_requests
            WHERE decision = 'pending' AND review_until > now()
            ORDER BY created_at DESC LIMIT 7
        """)
        ).fetchall()
        entries = [
            f"{request_text(row)}\nDelivery: {row['notification']}" for row in rows[:6]
        ]
        if len(rows) > 6:
            entries.append("Showing the six most recent requests.")
        return "\n\n".join(entries) or "No pending access requests."
    rows = await (
        await conn.execute("""
        SELECT g.*, LEAST(g.expires_at, s.expires_at) AS valid_until,
               r.full_name, r.company
        FROM access_grants g JOIN visitor_sessions s ON s.id = g.session_id
        LEFT JOIN access_requests r ON r.grant_id = g.id
        WHERE LEAST(g.expires_at, s.expires_at) > now() AND g.revoked_at IS NULL
        ORDER BY g.expires_at DESC, g.id LIMIT 9
    """)
    ).fetchall()
    entries = []
    for grant in rows[:8]:
        balance = await access.grant_balance(conn, grant)
        requester = ""
        if grant["full_name"]:
            name, company = escape(grant["full_name"]), escape(grant["company"])
            requester = f"<code>{name}</code> · <code>{company}</code>\n"
        entries.append(
            f"{requester}{balance['remaining_executions']} runs · "
            f"USD {balance['available_usd']:f} available · "
            f"until {balance['expires_at'].astimezone(UTC):%Y-%m-%d %H:%M UTC}\n"
            f"/revoke <code>{grant['id'].hex}</code>"
        )
    if len(rows) > 8:
        entries.append("Showing the eight grants with the latest expiry.")
    return "\n\n".join(entries) or "No active access grants."


async def mutate(
    conn: Conn,
    manager: ExecutionManager,
    update_id: int,
    date: int,
    command: str,
    grant_id: UUID | None,
) -> str:
    async with conn.transaction():
        await lock_settings(conn)
        settings = await access.settings_snapshot(conn)
        if not -60 <= settings["checked_at"].timestamp() - date <= 24 * 3600:
            return "This command has expired."
        receipt = await (
            await conn.execute(
                "SELECT reply FROM telegram_command_receipts WHERE update_id = %s",
                (update_id,),
            )
        ).fetchone()
        if receipt:
            return f"Previously processed. {receipt['reply']}"
        if grant_id:
            found = await access.revoke(conn, grant_id)
            reply = "Access revoked." if found else "Grant not found."
        elif command == "/disable":
            await access.set_enabled(conn, False)
            reply = "Live disabled. Submitted model requests may still incur charges."
        else:
            blocker = enable_blocker(manager, settings)
            if blocker:
                reply = f"Live enablement refused. {blocker}"
            else:
                await access.set_enabled(conn, True)
                reply = (
                    "Live enabled for eligible sessions within the configured budgets."
                )
        await conn.execute("""
            DELETE FROM telegram_command_receipts
            WHERE received_at < now() - interval '2 days'
        """)
        await conn.execute(
            "INSERT INTO telegram_command_receipts (update_id, reply) VALUES (%s, %s)",
            (update_id, reply),
        )
        return reply


@router.post("/webhooks/telegram", include_in_schema=False)
async def webhook(request: Request, manager: Engine) -> Response:
    telegram = request.app.state.telegram
    received = request.headers.get("x-telegram-bot-api-secret-token", "")
    if telegram is None or not compare_digest(
        received.encode(), telegram[0].secret.encode()
    ):
        return Response(status_code=403)
    config, bot = telegram
    try:
        update = Update.model_validate_json(await read_json(request, limit=16384))
    except ValidationError:
        return Response(status_code=400)
    try:
        if update.callback_query:
            status = await handle_callback(manager, update.callback_query, bot, config)
            return Response(status_code=status)

        message = update.message
        if not message:
            return Response(status_code=200)
        if not is_owner(config, message.chat, message.sender):
            return Response(status_code=403)

        command = (message.text or "").strip()
        match = REVOCATION.fullmatch(command)
        if command not in COMMANDS and not match:
            reply = "Commands: /status /usage /requests /access /enable /disable"
        else:
            async with manager.store.pool.connection() as conn:
                if command in ("/enable", "/disable") or match:
                    reply = await mutate(
                        conn,
                        manager,
                        update.update_id,
                        message.date,
                        command,
                        UUID(hex=match[1]) if match else None,
                    )
                else:
                    async with conn.transaction():
                        await conn.execute(
                            "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
                        )
                        reply = await query_command(conn, manager, command)
        delivered = await bot.call(
            "sendMessage",
            chat_id=config.chat,
            text=reply,
            parse_mode="HTML",
            link_preview_options={"is_disabled": True},
        )
        return Response(status_code=200 if delivered else 502)
    except LiveUnavailable:
        return Response(status_code=503)
