import asyncio
import json
from collections.abc import Awaitable, Callable, Sequence
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import wraps
from time import perf_counter
from typing import Any, Literal, cast
from uuid import UUID, uuid4

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import ChannelVersions, Checkpoint, CheckpointMetadata
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.types import INTERRUPT
from langgraph.errors import GraphInterrupt
from langgraph.runtime import Runtime
from mcp import ClientSession

from app.engine.contracts import (
    Component,
    Contract,
    EventDetails,
    EventType,
    JsonObject,
    Locale,
    Mode,
    ModelAdapter,
    ModelOperation,
    RunLimit,
)
from app.persistence.executions import ExecutionStore


class RunStopped(Exception):
    pass


@dataclass(frozen=True)
class Invocation:
    node_id: str | None
    operation_id: UUID


current_invocation: ContextVar[Invocation | None] = ContextVar(
    "current_invocation",
    default=None,
)
current_run: ContextVar[RunContext | None] = ContextVar("current_run", default=None)

Family = Literal["node", "model", "tool", "mcp.tool", "database.query"]
COMPONENTS: dict[Family, Component] = {
    "node": "langgraph",
    "model": "simulation_model",
    "tool": "python_tools",
    "database.query": "postgresql",
    "mcp.tool": "mcp_server",
}


def elapsed_ms(start: float) -> float:
    return round((perf_counter() - start) * 1000, 3)


@dataclass
class RunContext:
    run_id: UUID
    locale: Locale
    store: ExecutionStore
    model: ModelAdapter
    allowed_tools: frozenset[str]
    max_models: int
    max_tools: int
    mcp: ClientSession
    mode: Mode = "simulation"
    stop: asyncio.Event = field(default_factory=asyncio.Event)
    partial_result: JsonObject | None = None
    _model_calls: int = 0
    _tool_calls: int = 0
    _events: int = 0

    def ensure_running(self) -> None:
        if self.stop.is_set():
            raise RunStopped

    async def emit(self, event: EventDetails) -> None:
        if self._events >= 128:
            raise RunLimit("event_limit")
        self._events += 1
        if len(json.dumps(event.data).encode()) > 4096:
            event.data = {"omitted": "payload_limit"}
        await self.store.append(self.run_id, event)

    async def observe[T](
        self,
        family: Family,
        name: str,
        action: Callable[[], Awaitable[T]],
        *,
        data: JsonObject | None = None,
        component: Component | None = None,
        output: Callable[[T], JsonObject] | None = None,
    ) -> T:
        self.ensure_running()
        parent = current_invocation.get()
        node_id = name if family == "node" else parent.node_id if parent else None
        operation_id = uuid4()
        fields = {
            "component": component or COMPONENTS[family],
            "node_id": node_id,
            "operation_id": operation_id,
            "parent_operation_id": parent.operation_id if parent else None,
        }
        details: JsonObject = {"operation": name, **(data or {})}
        await self.emit(
            EventDetails(
                type=cast(EventType, f"{family}.started"),
                status="running",
                data=details,
                **fields,
            )
        )
        token = current_invocation.set(Invocation(node_id, operation_id))
        started = perf_counter()
        try:
            self.ensure_running()
            result = await action()
        except GraphInterrupt:
            await self.emit(
                EventDetails(
                    type="node.interrupted",
                    status="awaiting_approval",
                    duration_ms=elapsed_ms(started),
                    data={"operation": name},
                    **fields,
                )
            )
            raise
        except RunStopped, asyncio.CancelledError:
            await self.emit(
                EventDetails(
                    type=cast(EventType, f"{family}.cancelled"),
                    status="cancelled",
                    duration_ms=elapsed_ms(started),
                    data={"operation": name},
                    **fields,
                )
            )
            raise
        except Exception:
            await self.emit(
                EventDetails(
                    type=cast(EventType, f"{family}.failed"),
                    status="failed",
                    duration_ms=elapsed_ms(started),
                    data={"operation": name},
                    **fields,
                )
            )
            raise
        finally:
            current_invocation.reset(token)
        duration = elapsed_ms(started)
        await self.emit(
            EventDetails(
                type=cast(EventType, f"{family}.completed"),
                status="completed",
                duration_ms=duration,
                data={"operation": name, **(output(result) if output else {})},
                **fields,
            )
        )
        return result

    async def decide[Input: Contract, Output: Contract](
        self,
        operation: ModelOperation[Input, Output],
        value: Input,
    ) -> Output:
        self.ensure_running()
        if self.mode == "live":
            return await self.model.generate(operation, value)
        if self._model_calls >= self.max_models:
            raise RunLimit("model_call_limit")
        self._model_calls += 1

        async def generate() -> Output:
            response = await self.model.generate(operation, value)
            return operation.output.model_validate(response.model_dump())

        return await self.observe(
            "model",
            operation.name,
            generate,
            data={"input": value.model_dump(mode="json"), "simulated": True},
            output=lambda response: {
                "output": response.model_dump(mode="json"),
                "simulated": True,
                "api_cost_usd": "0",
                "usage_source": "simulation",
            },
        )

    async def tool[T](
        self,
        name: str,
        arguments: JsonObject,
        action: Callable[[], Awaitable[T]],
        *,
        output: Callable[[T], JsonObject],
        component: Component = "python_tools",
    ) -> T:
        self.ensure_running()
        if name not in self.allowed_tools:
            raise ValueError("Tool is outside the scenario allowlist")
        if self._tool_calls >= self.max_tools:
            raise RunLimit("tool_call_limit")
        self._tool_calls += 1
        return await self.observe(
            "tool",
            name,
            action,
            data={"arguments": arguments},
            component=component,
            output=output,
        )

    async def route(
        self, source: str, target: str, details: JsonObject | None = None
    ) -> str:
        self.ensure_running()
        await self.emit(
            EventDetails(
                type="route.selected",
                component="langgraph",
                node_id=source,
                status="completed",
                operation_id=uuid4(),
                data={**(details or {}), "source": source, "target": target},
            )
        )
        return target


def observed_node[State, Update](
    action: Callable[[State, Runtime[RunContext]], Awaitable[Update]],
) -> Callable[[State, Runtime[RunContext]], Awaitable[Update]]:
    @wraps(action)
    async def run(state: State, runtime: Runtime[RunContext]) -> Update:
        return await runtime.context.observe(
            "node", action.__name__, lambda: action(state, runtime)
        )

    return run


class ObservedPostgresSaver(AsyncPostgresSaver):
    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        started = perf_counter()
        saved = await super().aput(config, checkpoint, metadata, new_versions)
        if context := current_run.get():
            await context.emit(
                EventDetails(
                    type="checkpoint.saved",
                    component="postgresql",
                    status="completed",
                    operation_id=uuid4(),
                    duration_ms=elapsed_ms(started),
                    data={
                        "checkpoint_id": checkpoint["id"],
                        "step": metadata.get("step"),
                    },
                )
            )
        return saved

    async def aput_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        started = perf_counter()
        await super().aput_writes(config, writes, task_id, task_path)
        if (context := current_run.get()) and any(
            channel == INTERRUPT for channel, _ in writes
        ):
            await context.emit(
                EventDetails(
                    type="checkpoint.saved",
                    component="postgresql",
                    status="completed",
                    operation_id=uuid4(),
                    duration_ms=elapsed_ms(started),
                    data={
                        "checkpoint_id": config["configurable"]["checkpoint_id"],
                        "kind": "interrupt",
                    },
                )
            )
