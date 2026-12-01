import asyncio
import logging
from contextlib import aclosing
from dataclasses import dataclass
from time import perf_counter
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.errors import GraphRecursionError
from langgraph.types import Command
from langsmith import tracing_context
from mcp import ClientSession

from app.engine.contracts import (
    Approval,
    Contract,
    EventDetails,
    JsonObject,
    Locale,
    Mode,
    ModelAdapter,
    PendingAction,
    Run,
    RunLimit,
    RunStatus,
    SimulationModel,
)
from app.engine.observation import RunContext, RunStopped, current_run, elapsed_ms
from app.engine.registry import Scenario
from app.integrations.openai_model import ModelFailure, ProtectedOpenAI
from app.persistence.budget import LiveUnavailable
from app.persistence.executions import ExecutionStore

logger = logging.getLogger(__name__)


class UnknownWorkflow(Exception):
    pass


@dataclass(frozen=True)
class Limits:
    global_active: int = 4
    session_active: int = 1
    session_rate: int = 10
    network_rate: int = 40
    seconds: float = 20
    recursion: int = 20
    live_seconds: float = 90


class ExecutionManager:
    def __init__(
        self,
        store: ExecutionStore,
        checkpointer: BaseCheckpointSaver,
        scenarios: tuple[Scenario, ...],
        mcp: ClientSession,
        limits: Limits = Limits(),
        *,
        live: ProtectedOpenAI | None = None,
    ) -> None:
        self.store = store
        self.limits = limits
        self.scenarios = {scenario.metadata.id: scenario for scenario in scenarios}
        self.graphs = {
            key: scenario.compile_graph(checkpointer)
            for key, scenario in self.scenarios.items()
        }
        self.model = SimulationModel()
        self.live = live
        self.mcp = mcp
        self._active: dict[UUID, tuple[RunContext, asyncio.Task[None]]] = {}
        self._admission = asyncio.Lock()

    async def start(
        self,
        owner: UUID,
        network: str,
        workflow: str,
        mode: Mode,
        locale: Locale,
        raw_input: JsonObject,
    ) -> Run:
        if mode == "live" and self.live is None:
            raise LiveUnavailable("live_unconfigured")
        scenario = self.scenarios.get(workflow)
        if scenario is None:
            raise UnknownWorkflow
        value = scenario.input_model.model_validate(raw_input)
        async with self._admission:
            run = await self.store.create_run(
                owner,
                network,
                workflow,
                locale,
                value.model_dump(mode="json"),
                global_active=self.limits.global_active,
                session_active=self.limits.session_active,
                session_rate=self.limits.session_rate,
                network_rate=self.limits.network_rate,
                live=self.live.settings(workflow)
                if mode == "live" and self.live
                else None,
            )
            self._schedule(run)
        return run

    async def resume(self, owner: UUID, run_id: UUID, approval: Approval) -> Run | None:
        async with self._admission:
            run = await self.store.resume(
                owner,
                run_id,
                approval,
                global_active=self.limits.global_active,
                session_active=self.limits.session_active,
                live_settings=self.live.settings if self.live else None,
            )
            if run:
                self._schedule(run, approval)
        return run

    def _schedule(self, run: Run, approval: Approval | None = None) -> None:
        scenario = self.scenarios[run.workflow_id]
        model: ModelAdapter = self.model
        if run.mode == "live":
            assert self.live is not None
            model = self.live.for_run(run.id, run.workflow_id, run.locale)
        context = RunContext(
            run.id,
            run.locale,
            self.store,
            model,
            frozenset(scenario.metadata.allowed_tools),
            scenario.max_models,
            scenario.max_tools,
            self.mcp,
            mode=run.mode,
        )
        task = asyncio.create_task(
            self._execute(run, context, approval), name=f"workflow:{run.id}"
        )
        self._active[run.id] = (context, task)

        def forget(completed: asyncio.Task[None]) -> None:
            current = self._active.get(run.id)
            if current and current[1] is completed:
                del self._active[run.id]

        task.add_done_callback(forget)

    async def cancel(self, owner: UUID, run_id: UUID) -> Run | None:
        run = await self.store.request_cancel(owner, run_id)
        if run and run.cancel_requested and (active := self._active.get(run_id)):
            active[0].stop.set()
        return run

    async def close(self) -> None:
        active = list(self._active.values())
        for context, _ in active:
            context.stop.set()
        await asyncio.gather(*(task for _, task in active))

    async def _invoke(
        self, run: Run, context: RunContext, approval: Approval | None
    ) -> tuple[Contract | PendingAction, str | None]:
        graph = self.graphs[run.workflow_id]
        config = {
            "configurable": {"thread_id": str(run.id)},
            "recursion_limit": self.limits.recursion,
        }
        # The result comes from a successfully saved graph state.
        with tracing_context(enabled=False):
            stream = graph.astream(
                Command(resume=approval.model_dump(mode="json"))
                if approval
                else {"input": run.input},
                config,
                context=context,
                stream_mode="updates",
                durability="sync",
            )
            async with aclosing(stream):
                async for update in stream:
                    for node, change in update.items():
                        if node != "__interrupt__" and change:
                            if "partial_result" in change:
                                context.partial_result = (
                                    self.scenarios[run.workflow_id]
                                    .result_model.model_validate(
                                        change["partial_result"]
                                    )
                                    .model_dump(mode="json")
                                )
                            changes = {
                                key: value
                                for key, value in change.items()
                                if key != "partial_result"
                            }
                            await context.emit(
                                EventDetails(
                                    type="state.updated",
                                    component="langgraph",
                                    node_id=node,
                                    status="completed",
                                    data={"changes": changes},
                                )
                            )
                    context.ensure_running()
            snapshot = await graph.aget_state(config)
        if snapshot.interrupts:
            (pause,) = snapshot.interrupts
            return PendingAction.model_validate(pause.value), None
        return self.scenarios[run.workflow_id].result_model.model_validate(
            snapshot.values["result"]
        ), snapshot.values.get("limit_reason")

    async def _execute(
        self, run: Run, context: RunContext, approval: Approval | None
    ) -> None:
        started = perf_counter()
        status: RunStatus = "failed"
        reason: str | None = None
        result = None
        pending = None
        token = current_run.set(context)
        try:
            timeout = (
                self.limits.live_seconds if run.mode == "live" else self.limits.seconds
            )
            async with asyncio.timeout(timeout):
                if approval is None and not await self.store.start(run.id):
                    raise RunStopped
                context.ensure_running()
                output, reason = await self._invoke(run, context, approval)
                context.ensure_running()
                if isinstance(output, PendingAction):
                    pending = output
                    status = "awaiting_approval"
                else:
                    result = output.model_dump(mode="json")
                    status = "limit_reached" if reason else "completed"
        except RunStopped:
            # A persisted visitor cancellation takes precedence in finish().
            reason = "backend_interrupted"
        except TimeoutError:
            status, reason = "limit_reached", "execution_timeout"
        except GraphRecursionError:
            status, reason = "limit_reached", "graph_step_limit"
        except RunLimit as error:
            status, reason = "limit_reached", str(error)
        except ModelFailure as error:
            reason = str(error)
        except Exception as error:
            reason = "execution_failed"
            logger.error("Run %s failed (%s)", run.id, type(error).__name__)
        finally:
            current_run.reset(token)
            try:
                await self.store.finish(
                    run.id,
                    status,
                    reason=reason,
                    result=context.partial_result
                    if result is None and status == "limit_reached"
                    else result,
                    cancel_result=context.partial_result,
                    duration_ms=elapsed_ms(started),
                    pending=pending,
                )
            except Exception as error:
                # The next startup can recover a row if PostgreSQL was unavailable.
                logger.error(
                    "Could not finalize run %s (%s)", run.id, type(error).__name__
                )
