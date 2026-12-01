from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol
from uuid import UUID

from pydantic import BaseModel, ConfigDict, JsonValue

Locale = Literal["en", "it", "pt-BR"]
Mode = Literal["simulation", "live"]
JsonObject = dict[str, JsonValue]
RunStatus = Literal[
    "created", "running", "completed", "failed", "cancelled", "limit_reached"
]
ACTIVE_STATUSES = {"created", "running"}
EventType = Literal[
    "workflow.started",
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
    "checkpoint.saved",
]
Component = Literal[
    "fastapi", "langgraph", "simulation_model", "python_tools", "postgresql"
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Run(Contract):
    id: UUID
    workflow_id: str
    locale: Locale
    mode: Literal["simulation"]
    status: RunStatus
    input: JsonObject
    result: JsonObject | None
    reason: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    cancel_requested: bool


class EventDetails(Contract):
    type: EventType
    component: Component
    status: (
        Literal["running", "completed", "failed", "cancelled", "limit_reached"] | None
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
    mode: Literal["simulation"] = "simulation"


@dataclass(frozen=True)
class ModelOperation[Input: Contract, Output: Contract]:
    name: str
    output: type[Output]
    simulate: Callable[[Input], Output]


class ModelAdapter(Protocol):
    async def generate[Input: Contract, Output: Contract](
        self, operation: ModelOperation[Input, Output], value: Input
    ) -> Output: ...


class SimulationModel:
    async def generate[Input: Contract, Output: Contract](
        self, operation: ModelOperation[Input, Output], value: Input
    ) -> Output:
        return operation.simulate(value)
