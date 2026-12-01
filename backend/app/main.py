import logging
import os
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Literal

import psycopg
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout, TooManyRequests
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.access import router as access_router
from app.api.runs import APIError, error_response, router
from app.api.telegram import router as telegram_router
from app.engine.manager import ExecutionManager
from app.engine.observation import ObservedPostgresSaver
from app.integrations.openai_model import ProtectedOpenAI
from app.integrations.support_mcp import support_mcp
from app.integrations.telegram import telegram_from_env
from app.persistence.executions import ExecutionStore
from app.workflows.customer_support import SUPPORT
from app.workflows.product_launch.graph import PRODUCT_LAUNCH
from app.workflows.project_planner.graph import PROJECT_PLANNER
from app.workflows.quality_review.graph import QUALITY_REVIEW


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.engine = None
    if not (url := os.getenv("DATABASE_URL")):
        yield
        return
    async with AsyncConnectionPool(
        url,
        open=False,
        min_size=1,
        max_size=8,
        max_waiting=32,
        timeout=3,
        kwargs={
            "connect_timeout": 3,
            "autocommit": True,
            "row_factory": dict_row,
            "options": "-c statement_timeout=5000",
        },
    ) as pool:
        await pool.wait(timeout=5)
        saver = ObservedPostgresSaver(
            pool,
            serde=JsonPlusSerializer(allowed_msgpack_modules=None),
        )
        await saver.setup()
        store = ExecutionStore(pool)
        await store.recover_orphans()
        await store.maintain_retention()
        try:
            live = ProtectedOpenAI.from_env(store)
        except ValidationError:
            logging.getLogger(__name__).warning("Invalid Live configuration")
            live = None
        async with AsyncExitStack() as stack:
            app.state.telegram = await stack.enter_async_context(telegram_from_env())
            if live:
                await stack.enter_async_context(live.client)
            mcp = await stack.enter_async_context(support_mcp(url))
            app.state.engine = ExecutionManager(
                store,
                saver,
                (SUPPORT, PRODUCT_LAUNCH, QUALITY_REVIEW, PROJECT_PLANNER),
                mcp,
                live=live,
            )
            try:
                yield
            finally:
                await app.state.engine.close()
                app.state.engine = None
                app.state.telegram = None


def create_app() -> FastAPI:
    app = FastAPI(title="AgentFlow Lab API", lifespan=lifespan)
    app.state.engine = None
    app.state.telegram = None
    app.state.origins = frozenset(
        origin.strip()
        for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
        if origin.strip() and "*" not in origin
    )
    app.state.secure_cookie = os.getenv("COOKIE_SECURE", "true").lower() != "false"
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(app.state.origins),
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Last-Event-ID"],
    )
    app.include_router(router)
    app.include_router(access_router)
    app.include_router(telegram_router)

    @app.exception_handler(APIError)
    async def handle_api_error(request: Request, error: APIError) -> JSONResponse:
        return JSONResponse(
            error_response(request, error).model_dump(exclude_none=True),
            status_code=error.status,
            headers={"Cache-Control": "no-store"},
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_input(
        request: Request, _: RequestValidationError
    ) -> JSONResponse:
        return await handle_api_error(request, APIError(422, "invalid_input"))

    @app.exception_handler(psycopg.Error)
    @app.exception_handler(PoolTimeout)
    @app.exception_handler(TooManyRequests)
    async def unavailable(request: Request, _: Exception) -> JSONResponse:
        return await handle_api_error(request, APIError(503, "database_unavailable"))

    app.get("/health", responses={503: {"model": Health}})(health)
    return app


class Health(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unavailable"]
    live_enabled: bool = False


def check_database() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as connection:
        connection.execute("SELECT 1").fetchone()


async def health(request: Request, response: Response) -> Health:
    manager = request.app.state.engine
    live_enabled = False
    try:
        await run_in_threadpool(check_database)
        if manager and manager.live:
            async with manager.store.pool.connection() as conn:
                row = await (
                    await conn.execute(
                        "SELECT live_enabled FROM app_settings WHERE singleton"
                    )
                ).fetchone()
                live_enabled = bool(row and row["live_enabled"])
    except KeyError, psycopg.Error, PoolTimeout, TooManyRequests:
        response.status_code = 503
        return Health(status="unavailable", database="unavailable")
    return Health(status="ok", database="ok", live_enabled=live_enabled)


app = create_app()
