import asyncio
import hashlib
import ipaddress
import re
import secrets
from collections.abc import AsyncIterator
from time import monotonic
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import StreamingResponse
from psycopg import Error as DatabaseError
from psycopg_pool import PoolTimeout, TooManyRequests
from pydantic import Field, ValidationError, WithJsonSchema

from app.engine.contracts import (
    ACTIVE_STATUSES,
    Approval,
    Contract,
    ExecutionEvent,
    JsonObject,
    Locale,
    Mode,
    Run,
    RunLimit,
)
from app.engine.manager import ExecutionManager, UnknownWorkflow
from app.engine.registry import WorkflowMetadata
from app.persistence.budget import LiveUnavailable
from app.persistence.executions import ApprovalConflict

router = APIRouter()
COOKIE = "agentflow_session"
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")
INPUT_BYTES = 4096
MAX_CURSOR = 2_147_483_647
FINANCIAL_EVENT_FIELDS = {
    "api_cost_usd",
    "uncertain_cost_usd",
    "reserved_usd",
    "released_usd",
    "cost_source",
    "reservation_moved",
}


def visitor_reason(reason: str | None) -> str | None:
    if reason in ("monthly_budget", "grant_budget", "run_budget"):
        return "live_access_limit"
    if reason in (
        "reservation_unavailable",
        "price_unverified",
        "live_policy_unavailable",
    ):
        return "live_unconfigured"
    if reason == "model_price_mismatch":
        return "model_provider_unavailable"
    return reason


def visitor_run(run: Run) -> Run:
    return run.model_copy(update={"reason": visitor_reason(run.reason)})


def visitor_event(event: ExecutionEvent) -> ExecutionEvent:
    data = {
        key: value
        for key, value in event.data.items()
        if key not in FINANCIAL_EVENT_FIELDS
        and (key != "usage_source" or value != "reservation")
    }
    if isinstance(reason := data.get("reason"), str):
        data["reason"] = visitor_reason(reason)
    return event.model_copy(update={"data": data})


class APIError(Exception):
    def __init__(self, status: int, code: str, reason: str | None = None) -> None:
        self.status = status
        self.code = code
        self.reason = reason


class ErrorResponse(Contract):
    code: str
    message: str
    reason: str | None = None


ERRORS: dict[str, tuple[str, str, str]] = {
    "origin_denied": (
        "Request origin denied.",
        "Origine della richiesta non consentita.",
        "Origem da solicitação não permitida.",
    ),
    "database_unavailable": (
        "Execution storage is unavailable.",
        "Archivio non disponibile.",
        "Armazenamento indisponível.",
    ),
    "session_required": (
        "Start an anonymous session.",
        "Avvia una sessione anonima.",
        "Inicie uma sessão anônima.",
    ),
    "run_not_found": (
        "Run not found.",
        "Esecuzione non trovata.",
        "Execução não encontrada.",
    ),
    "workflow_not_found": (
        "Workflow not found.",
        "Flusso non trovato.",
        "Fluxo não encontrado.",
    ),
    "live_unavailable": (
        "Live Mode is unavailable.",
        "Modalità Live non disponibile.",
        "Modo Live indisponível.",
    ),
    "invalid_input": (
        "Check the request fields.",
        "Verifica i campi della richiesta.",
        "Verifique os campos da solicitação.",
    ),
    "invalid_cursor": (
        "Invalid event cursor.",
        "Cursore eventi non valido.",
        "Cursor de eventos inválido.",
    ),
    "body_too_large": (
        "Request body is too large.",
        "Richiesta troppo grande.",
        "Corpo da solicitação muito grande.",
    ),
    "json_required": (
        "Send a JSON request.",
        "Invia una richiesta JSON.",
        "Envie uma solicitação JSON.",
    ),
    "approval_conflict": (
        "This action is no longer awaiting a decision.",
        "Questa operazione non è più in attesa di una decisione.",
        "Esta operação não está mais aguardando uma decisão.",
    ),
    "access_unconfigured": (
        "Live access requests are currently unavailable.",
        "Le richieste di accesso Live sono al momento indisponibili.",
        "As solicitações de acesso ao modo Live estão indisponíveis no momento.",
    ),
    "access_pending": (
        "This session already has a pending request.",
        "Questa sessione ha già una richiesta in attesa.",
        "Esta sessão já tem uma solicitação pendente.",
    ),
    "access_already_granted": (
        "This session already has a Live grant.",
        "Questa sessione ha già un'autorizzazione Live.",
        "Esta sessão já tem uma autorização para o modo Live.",
    ),
    "access_retry_unavailable": (
        "Notification retry is currently unavailable.",
        "Al momento non è possibile reinviare la notifica.",
        "O reenvio da notificação está indisponível no momento.",
    ),
    "access_cooldown": (
        "Wait at least 10 minutes between new requests.",
        "Attendi almeno 10 minuti tra nuove richieste.",
        "Aguarde pelo menos 10 minutos entre novas solicitações.",
    ),
    "access_rate_limit": (
        "Too many access requests. Try again later.",
        "Troppe richieste di accesso. Riprova più tardi.",
        "Muitas solicitações de acesso. Tente novamente mais tarde.",
    ),
    "run_limit": (
        "Execution limit reached.",
        "Limite di esecuzione raggiunto.",
        "Limite de execução atingido.",
    ),
}


def error_response(request: Request, error: APIError) -> ErrorResponse:
    language = request.headers.get("accept-language", "").lower()
    index = 1 if language.startswith("it") else 2 if language.startswith("pt") else 0
    return ErrorResponse(
        code=error.code,
        message=ERRORS[error.code][index],
        reason=visitor_reason(error.reason),
    )


class CreateRun(Contract):
    workflow_id: Annotated[str, Field(strict=True, min_length=1, max_length=50)]
    mode: Mode = "simulation"
    locale: Locale = "en"
    input: Annotated[JsonObject, WithJsonSchema({"type": "object"})]


def engine(request: Request) -> ExecutionManager:
    manager = request.app.state.engine
    if manager is None:
        raise APIError(503, "database_unavailable")
    return manager


Engine = Annotated[ExecutionManager, Depends(engine)]


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None:
        if origin not in request.app.state.origins:
            raise APIError(403, "origin_denied")
    elif "sec-fetch-site" in request.headers:
        raise APIError(403, "origin_denied")


def fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def network_key(request: Request) -> str:
    try:
        address = ipaddress.ip_address(request.client.host if request.client else "")
    except ValueError:
        return fingerprint("unknown")
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    prefix = 24 if address.version == 4 else 64
    return fingerprint(str(ipaddress.ip_network((address, prefix), strict=False)))


async def session_id(request: Request, manager: Engine) -> UUID | None:
    token = request.cookies.get(COOKIE, "")
    if TOKEN_PATTERN.fullmatch(token):
        return await manager.store.session(fingerprint(token))
    return None


async def require_session(
    response: Response,
    owner: Annotated[UUID | None, Depends(session_id)],
) -> UUID:
    if owner is None:
        raise APIError(401, "session_required")
    response.headers["Cache-Control"] = "no-store"
    return owner


Owner = Annotated[UUID, Depends(require_session)]


@router.post("/session", status_code=204, dependencies=[Depends(check_origin)])
async def establish_session(
    request: Request,
    response: Response,
    manager: Engine,
    owner: Annotated[UUID | None, Depends(session_id)],
) -> None:
    response.headers["Cache-Control"] = "no-store"
    await manager.store.maintain_retention()
    if owner is None:
        token = secrets.token_urlsafe(32)
        await manager.store.create_session(fingerprint(token))
        response.set_cookie(
            COOKIE,
            token,
            max_age=7 * 24 * 3600,
            httponly=True,
            secure=request.app.state.secure_cookie,
            samesite="lax",
        )


@router.get("/workflows")
async def workflows(manager: Engine) -> list[WorkflowMetadata]:
    return [scenario.metadata for scenario in manager.scenarios.values()]


@router.post(
    "/runs",
    status_code=202,
    dependencies=[Depends(check_origin)],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": CreateRun.model_json_schema()},
            },
        }
    },
)
async def create_run(request: Request, manager: Engine, owner: Owner) -> Run:
    try:
        command = CreateRun.model_validate_json(await read_json(request))
        run = await manager.start(
            owner,
            network_key(request),
            command.workflow_id,
            command.mode,
            command.locale,
            command.input,
        )
    except ValidationError:
        raise APIError(422, "invalid_input") from None
    except LiveUnavailable as error:
        raise APIError(403, "live_unavailable", str(error)) from None
    except UnknownWorkflow:
        raise APIError(404, "workflow_not_found") from None
    except RunLimit as error:
        raise APIError(429, "run_limit", str(error)) from None
    return visitor_run(run)


async def read_json(request: Request, *, limit: int = INPUT_BYTES) -> bytearray:
    if (
        request.headers.get("content-type", "").split(";")[0].strip().lower()
        != "application/json"
    ):
        raise APIError(415, "json_required")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > limit:
            raise APIError(413, "body_too_large")
        body.extend(chunk)
    return body


@router.get("/runs")
async def recent_runs(
    manager: Engine,
    owner: Owner,
    workflow_id: Annotated[str | None, Query(max_length=50)] = None,
) -> list[Run]:
    runs = await manager.store.recent_runs(owner, workflow_id)
    return [visitor_run(run) for run in runs]


@router.get("/runs/{run_id}")
async def get_run(run_id: UUID, manager: Engine, owner: Owner) -> Run:
    run = await manager.store.owned_run(owner, run_id)
    if run is None:
        raise APIError(404, "run_not_found")
    return visitor_run(run)


@router.post(
    "/runs/{run_id}/resume",
    status_code=202,
    dependencies=[Depends(check_origin)],
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": Approval.model_json_schema()}},
        }
    },
)
async def resume_run(
    run_id: UUID, request: Request, manager: Engine, owner: Owner
) -> Run:
    try:
        approval = Approval.model_validate_json(await read_json(request))
        run = await manager.resume(owner, run_id, approval)
    except ValidationError:
        raise APIError(422, "invalid_input") from None
    except ApprovalConflict:
        raise APIError(409, "approval_conflict") from None
    except LiveUnavailable as error:
        raise APIError(403, "live_unavailable", str(error)) from None
    except RunLimit as error:
        raise APIError(429, "run_limit", str(error)) from None
    if run is None:
        raise APIError(404, "run_not_found")
    return visitor_run(run)


@router.post("/runs/{run_id}/cancel", dependencies=[Depends(check_origin)])
async def cancel_run(run_id: UUID, manager: Engine, owner: Owner) -> Run:
    run = await manager.cancel(owner, run_id)
    if run is None:
        raise APIError(404, "run_not_found")
    return visitor_run(run)


@router.get(
    "/runs/{run_id}/events",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {"schema": {"type": "string"}}}}},
)
async def run_events(
    run_id: UUID,
    manager: Engine,
    owner: Owner,
    after: Annotated[int, Query(ge=0, le=MAX_CURSOR)] = 0,
    last_event_id: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    if last_event_id:
        if (
            not re.fullmatch(r"[0-9]{1,10}", last_event_id)
            or int(last_event_id) > MAX_CURSOR
        ):
            raise APIError(400, "invalid_cursor")
        after = int(last_event_id)
    await get_run(run_id, manager, owner)

    async def stream() -> AsyncIterator[str]:
        cursor = after
        heartbeat_at = monotonic() + 10
        while True:
            try:
                run, events = await manager.store.event_page(owner, run_id, cursor)
            except DatabaseError, PoolTimeout, TooManyRequests:
                # The client can reconnect from its last received sequence.
                return
            if run is None:
                return
            if events:
                for event in events:
                    cursor = event.sequence
                    payload = visitor_event(event).model_dump_json()
                    yield f"id: {cursor}\ndata: {payload}\n\n"
                heartbeat_at = monotonic() + 10
                continue
            if run.status not in ACTIVE_STATUSES and run.status != "awaiting_approval":
                return
            if monotonic() >= heartbeat_at:
                yield ": heartbeat\n\n"
                heartbeat_at = monotonic() + 10
            await asyncio.sleep(0.25)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-store", "X-Accel-Buffering": "no"},
    )
