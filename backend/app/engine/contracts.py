from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue

Locale = Literal["en", "it", "pt-BR"]
Mode = Literal["simulation", "live"]
JsonObject = dict[str, JsonValue]
RunStatus = Literal[
    "created",
    "running",
    "awaiting_approval",
    "completed",
    "failed",
    "cancelled",
    "limit_reached",
]
ACTIVE_STATUSES = {"created", "running"}
EventType = Literal[
    "workflow.started",
    "workflow.interrupted",
    "workflow.resumed",
    "workflow.completed",
    "workflow.failed",
    "workflow.cancel_requested",
    "workflow.cancelled",
    "workflow.limit_reached",
    "node.started",
    "node.completed",
    "node.failed",
    "node.cancelled",
    "state.updated",
    "route.selected",
    "model.started",
    "model.completed",
    "model.failed",
    "model.cancelled",
    "tool.started",
    "tool.completed",
    "tool.failed",
    "tool.cancelled",
    "database.query.started",
    "database.query.completed",
    "database.query.failed",
    "database.query.cancelled",
    "node.interrupted",
    "mcp.tool.started",
    "mcp.tool.completed",
    "mcp.tool.failed",
    "mcp.tool.cancelled",
    "checkpoint.saved",
    "retry.scheduled",
    "budget.reserved",
    "budget.denied",
]
Component = Literal[
    "fastapi",
    "langgraph",
    "simulation_model",
    "openai",
    "python_tools",
    "pandas",
    "numpy",
    "mcp_client",
    "mcp_server",
    "postgresql",
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RunLimit(Exception):
    """Contains a stable, public limit reason."""


ApprovalDecision = Literal["approve", "reject"]


class PendingAction(Contract):
    model_config = ConfigDict(frozen=True)
    id: UUID
    action: Literal["refund", "cancel_order"]
    order_id: str
    amount_cents: int = Field(strict=True, ge=0)
    currency: Literal["EUR"] = "EUR"


class RecordedAction(PendingAction):
    recorded_at: datetime


class Approval(Contract):
    action_id: UUID
    decision: ApprovalDecision


class Run(Contract):
    id: UUID
    workflow_id: str
    locale: Locale
    mode: Mode
    status: RunStatus
    input: JsonObject
    result: JsonObject | None
    reason: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    cancel_requested: bool
    pending_action: PendingAction | None
    revision: int


class EventDetails(Contract):
    type: EventType
    component: Component
    status: (
        Literal[
            "running",
            "awaiting_approval",
            "completed",
            "failed",
            "cancelled",
            "limit_reached",
        ]
        | None
    ) = None
    node_id: str | None = None
    operation_id: UUID | None = None
    parent_operation_id: UUID | None = None
    duration_ms: float | None = None
    data: JsonObject = {}


class ExecutionEvent(EventDetails):
    run_id: UUID
    sequence: int
    timestamp: datetime
    mode: Mode = "simulation"


@dataclass(frozen=True)
class ModelOperation[Input: Contract, Output: Contract]:
    name: str
    output: type[Output]
    simulate: Callable[[Input], Output]
    instructions: str = ""
    function: bool = False


class ModelAdapter(Protocol):
    async def generate[Input: Contract, Output: Contract](
        self, operation: ModelOperation[Input, Output], value: Input
    ) -> Output: ...


class SimulationModel:
    async def generate[Input: Contract, Output: Contract](
        self, operation: ModelOperation[Input, Output], value: Input
    ) -> Output:
        return operation.simulate(value)
