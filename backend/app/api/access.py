import re
from datetime import UTC, datetime
from decimal import Decimal
from html import escape
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from psycopg.rows import DictRow
from pydantic import StringConstraints, ValidationError, field_validator

from app.api.runs import (
    APIError,
    Engine,
    Owner,
    check_origin,
    network_key,
    read_json,
    visitor_reason,
)
from app.engine.contracts import Contract
from app.engine.manager import ExecutionManager
from app.persistence import access
from app.persistence.budget import ZERO, LiveUnavailable

router = APIRouter(prefix="/access")

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
LinkedIn = Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)]


class AccessFields(Contract):
    full_name: ShortText
    company: ShortText
    linkedin: LinkedIn | None = None

    @field_validator("full_name", "company")
    @classmethod
    def single_line(cls, value: str) -> str:
        if not value.isprintable():
            raise ValueError("Text must be a single printable line")
        return value

    @field_validator("linkedin")
    @classmethod
    def profile_url(cls, value: str | None) -> str | None:
        if not value:
            return None
        match = re.fullmatch(
            r"https://(?:www\.|[a-z]{2}\.)?linkedin\.com/in/"
            r"((?:[A-Za-z0-9_-]|%[0-9a-f]{2})+)/?(?:[?#][^\s]*)?",
            value,
            re.IGNORECASE | re.ASCII,
        )
        if not match:
            raise ValueError("Expected an HTTPS LinkedIn profile URL")
        # Strip tracking parameters and normalize the host. The server never fetches it.
        return f"https://www.linkedin.com/in/{match[1]}"


class Allowance(Contract):
    remaining_executions: int
    expires_at: datetime


class ProposedLimits(Contract):
    validity_hours: float
    executions: int


class AccessStatus(Contract):
    state: Literal["none", "pending", "approved", "rejected", "expired", "revoked"]
    notification: Literal["sending", "sent", "unconfirmed"] | None = None
    retry_at: datetime | None = None
    retry_ready: bool = False
    requests_available: bool
    can_request: bool
    grant: Allowance | None = None
    proposed: ProposedLimits
    workflow_denials: dict[str, str | None]


def request_text(row: DictRow) -> str:
    fields = f"Name: <code>{escape(row['full_name'])}</code>\n"
    fields += f"Company: <code>{escape(row['company'])}</code>"
    if row["linkedin"]:
        fields += f"\nLinkedIn: <code>{escape(row['linkedin'])}</code>"
    created = row["created_at"].astimezone(UTC)
    return f"Live access request · {created:%Y-%m-%d %H:%M UTC}\n{fields}"


def workflow_denials(
    manager: ExecutionManager,
    settings: DictRow,
    monthly: Decimal,
    grant_available: Decimal | None,
    state: str,
) -> dict[str, str | None]:
    denials: dict[str, str | None] = {}
    for workflow in manager.scenarios:
        if manager.live is None:
            reason = "live_unconfigured"
        elif not settings["live_enabled"]:
            reason = "live_disabled"
        elif grant_available is None or state != "approved":
            reason = "grant_unavailable"
        else:
            policy, price = manager.live.settings(workflow)
            if not price.verified_on(settings["checked_at"]):
                reason = "price_unverified"
            elif price.reservation(policy) > policy.run_usd:
                reason = "run_budget"
            elif monthly < policy.run_usd:
                reason = "monthly_budget"
            elif grant_available < policy.run_usd:
                reason = "grant_budget"
            else:
                reason = None
        denials[workflow] = visitor_reason(reason)
    return denials


def minimum_run_reservation(manager: ExecutionManager) -> Decimal:
    if manager.live is None:
        return ZERO
    return min(
        manager.live.settings(workflow)[0].run_usd for workflow in manager.scenarios
    )


async def visitor_status(
    request: Request, manager: Engine, owner: Owner
) -> AccessStatus:
    async with manager.store.pool.connection() as conn, conn.transaction():
        await conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        settings = await access.settings_snapshot(conn)
        latest = await access.latest_request(conn, owner)
        grant = await access.session_grant(conn, owner)
        monthly = await access.monthly_balance(conn, settings)
        balance = await access.grant_balance(conn, grant) if grant else None
    now = settings["checked_at"]
    state = latest["decision"] if latest else "none"
    if state == "pending" and latest["review_until"] <= now:
        state = "expired"
    allowance = None
    if grant and balance:
        if grant["revoked_at"]:
            grant_state = "revoked"
        elif (
            balance["expires_at"] <= now
            or balance["remaining_executions"] == 0
            or access.exhausted(
                balance["uncommitted_usd"], minimum_run_reservation(manager)
            )
        ):
            grant_state = "expired"
        else:
            grant_state = "approved"
        if grant_state == "approved" or state in ("none", "approved"):
            state = grant_state
            allowance = Allowance(
                **{key: balance[key] for key in Allowance.model_fields}
            )
    notification = retry_at = None
    configured = request.app.state.telegram is not None
    if state == "pending":
        notification = latest["notification"]
        if (
            notification == "sending"
            and now >= latest["notified_at"] + access.RETRY_DELAY
        ):
            notification = "unconfirmed"
        if (
            configured
            and notification != "sent"
            and latest["notification_attempts"] < 2
        ):
            retry_at = latest["notified_at"] + access.RETRY_DELAY
    return AccessStatus(
        state=state,
        notification=notification,
        retry_at=retry_at,
        retry_ready=bool(retry_at and retry_at <= now),
        requests_available=configured,
        can_request=configured and state not in ("pending", "approved"),
        grant=allowance,
        proposed=ProposedLimits(
            validity_hours=settings["grant_validity"].total_seconds() / 3600,
            executions=settings["grant_executions"],
        ),
        workflow_denials=workflow_denials(
            manager,
            settings,
            monthly["available"],
            balance["available_usd"] if balance else None,
            state,
        ),
    )


async def submit(
    request: Request, manager: Engine, owner: Owner, fields: AccessFields | None
) -> AccessStatus:
    telegram = request.app.state.telegram
    if telegram is None:
        raise APIError(503, "access_unconfigured")
    config, bot = telegram
    try:
        async with manager.store.pool.connection() as conn:
            row, settings = await access.claim_notification(
                conn,
                owner,
                network_key(request),
                (fields.full_name, fields.company, fields.linkedin) if fields else None,
                minimum_run_reservation(manager),
            )
    except access.AccessConflict as error:
        code = str(error)
        status = (
            401
            if code == "session_required"
            else (429 if code in ("access_cooldown", "access_rate_limit") else 409)
        )
        raise APIError(status, code) from None
    except LiveUnavailable:
        raise APIError(503, "access_unconfigured") from None
    text = (
        f"{request_text(row)}\n\n"
        f"Proposed grant: {settings['grant_validity']}, "
        f"{settings['grant_executions']} runs, USD {settings['grant_budget_usd']:f}."
    )
    sent = await bot.call(
        "sendMessage",
        chat_id=config.chat,
        text=text,
        parse_mode="HTML",
        link_preview_options={"is_disabled": True},
        reply_markup={
            "inline_keyboard": [
                [
                    {"text": "Approve", "callback_data": f"approve:{row['id'].hex}"},
                    {"text": "Reject", "callback_data": f"reject:{row['id'].hex}"},
                ]
            ]
        },
    )
    async with manager.store.pool.connection() as conn:
        await access.record_notification(conn, row, sent)
    return await visitor_status(request, manager, owner)


@router.get("/status")
async def get_status(request: Request, manager: Engine, owner: Owner) -> AccessStatus:
    try:
        return await visitor_status(request, manager, owner)
    except LiveUnavailable:
        raise APIError(503, "access_unconfigured") from None


@router.post("/requests", status_code=201, dependencies=[Depends(check_origin)])
async def create_request(
    request: Request, manager: Engine, owner: Owner
) -> AccessStatus:
    try:
        fields = AccessFields.model_validate_json(await read_json(request))
    except ValidationError:
        raise APIError(422, "invalid_input") from None
    return await submit(request, manager, owner, fields)


@router.post("/requests/retry", dependencies=[Depends(check_origin)])
async def retry_notification(
    request: Request, manager: Engine, owner: Owner
) -> AccessStatus:
    return await submit(request, manager, owner, None)
