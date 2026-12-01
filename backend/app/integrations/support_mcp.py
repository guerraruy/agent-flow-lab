"""Manage the single retailer MCP subprocess for the backend lifespan."""

import asyncio
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import Field

from app.engine.contracts import Contract, JsonObject


class DatabaseSpan(Contract):
    started_at: datetime
    duration_ms: float = Field(ge=0, allow_inf_nan=False)


class LookupResult(Contract):
    record: JsonObject | None
    database: DatabaseSpan


@asynccontextmanager
async def support_mcp(database_url: str) -> AsyncIterator[ClientSession]:
    env = {"DATABASE_URL": database_url}
    if password := os.getenv("PGPASSWORD"):
        env["PGPASSWORD"] = password
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "app.integrations.support_mcp_server"],
        env=env,
    )
    async with (
        stdio_client(params) as (read, write),
        ClientSession(
            read, write, read_timeout_seconds=timedelta(seconds=7)
        ) as session,
    ):
        async with asyncio.timeout(8):
            await session.initialize()
        yield session
