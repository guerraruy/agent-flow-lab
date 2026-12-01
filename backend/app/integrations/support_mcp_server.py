"""Local read-only MCP server for fictional order data."""

import os
from datetime import UTC, datetime
from time import perf_counter
from typing import Annotated

import psycopg
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from psycopg.rows import dict_row
from pydantic import Field

from app.engine.contracts import JsonObject

server = FastMCP("AgentFlow fictional retailer")
read_only = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
OrderID = Annotated[str, Field(strict=True, pattern=r"^ORD-[0-9]{4}$")]


async def lookup(sql: str, order_id: OrderID) -> JsonObject:
    started_at = datetime.now(UTC)
    start = perf_counter()
    # The query and connection are read-only, with static SQL at each tool.
    async with await psycopg.AsyncConnection.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=3,
        options="-c default_transaction_read_only=on -c statement_timeout=3000",
    ) as conn:
        row = await (await conn.execute(sql, (order_id,))).fetchone()
    return {
        "record": row,
        "database": {
            "started_at": started_at.isoformat(),
            "duration_ms": round((perf_counter() - start) * 1000, 3),
        },
    }


@server.tool(annotations=read_only)
async def get_order(order_id: OrderID) -> JsonObject:
    """Get status, age and exact total in EUR cents for a fictional order."""
    return await lookup(
        "SELECT order_id, status, age_days, total_cents FROM orders "
        "WHERE order_id = %s",
        order_id,
    )


@server.tool(annotations=read_only)
async def get_shipment(order_id: OrderID) -> JsonObject:
    """Get the fictional shipment status for an order."""
    return await lookup(
        "SELECT order_id, status FROM shipments WHERE order_id = %s", order_id
    )


@server.tool(annotations=read_only)
async def get_payment_status(order_id: OrderID) -> JsonObject:
    """Get the fictional payment status for an order."""
    return await lookup(
        "SELECT order_id, status FROM payments WHERE order_id = %s", order_id
    )


if __name__ == "__main__":
    server.run(transport="stdio")
