import asyncio
import logging
from contextlib import aclosing
from dataclasses import dataclass
from time import perf_counter
from uuid import UUID

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.errors import GraphRecursionError
from langsmith import tracing_context

from app.engine.contracts import (
    Contract,
    EventDetails,
    JsonObject,
    Locale,
    Mode,
    Run,
    RunStatus,
    SimulationModel,
)
from app.engine.observation import RunContext, RunStopped, current_run, elapsed_ms
from app.engine.registry import Scenario
from app.persistence.executions import ExecutionStore, RunLimit

logger = logging.getLogger(__name__)


class LiveUnavailable(Exception):
    pass


class UnknownWorkflow(Exception):
    pass


@dataclass(frozen=True)
class Limits:
    global_active: int = 4
    session_active: int = 1
    session_rate: int = 10
    network_rate: int = 40
    seconds: float = 20
    recursion: int = 12


class ExecutionManager:
    def __init__(
        self,
        store: ExecutionStore,
        checkpointer: BaseCheckpointSaver,
        scenarios: tuple[Scenario, ...],
        limits: Limits = Limits(),
    ) -> None:
        self.store = store
        self.limits = limits
        self.scenarios = {scenario.metadata.id: scenario for scenario in scenarios}
        self.graphs = {
            key: scenario.compile_graph(checkpointer)
            for key, scenario in self.scenarios.items()
        }
        self.model = SimulationModel()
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
        if mode != "simulation":
            raise LiveUnavailable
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
            )
            context = RunContext(
                run.id,
                run.locale,
                self.store,
                self.model,
                frozenset(scenario.metadata.allowed_tools),
                scenario.max_models,
                scenario.max_tools,
            )
            task = asyncio.create_task(
                self._execute(run, context), name=f"workflow:{run.id}"
            )
            self._active[run.id] = (context, task)
            task.add_done_callback(lambda _: self._active.pop(run.id, None))
        return run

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

    async def _invoke(self, run: Run, context: RunContext) -> Contract:
        graph = self.graphs[run.workflow_id]
        config = {
            "configurable": {"thread_id": str(run.id)},
            "recursion_limit": self.limits.recursion,
        }
        # The result comes from a successfully saved graph state.
        with tracing_context(enabled=False):
            stream = graph.astream(
                {"input": run.input},
                config,
                context=context,
                stream_mode="updates",
                durability="sync",
            )
            async with aclosing(stream):
                async for update in stream:
                    for node, change in update.items():
                        if change:
                            await context.emit(
                                EventDetails(
                                    type="state.updated",
                                    component="langgraph",
                                    node_id=node,
                                    status="completed",
                                    data={"changes": change},
                                )
                            )
                    context.ensure_running()
            snapshot = await graph.aget_state(config)
        return self.scenarios[run.workflow_id].result_model.model_validate(
            snapshot.values["result"]
        )

    async def _execute(self, run: Run, context: RunContext) -> None:
        started = perf_counter()
        status: RunStatus = "failed"
        reason: str | None = None
        result = None
        token = current_run.set(context)
        try:
            async with asyncio.timeout(self.limits.seconds):
                if not await self.store.start(run.id):
                    raise RunStopped
                context.ensure_running()
                output = await self._invoke(run, context)
                context.ensure_running()
                result = output.model_dump(mode="json")
                status = "completed"
        except RunStopped:
            # A persisted visitor cancellation takes precedence in finish().
            reason = "backend_interrupted"
        except TimeoutError:
            status, reason = "limit_reached", "execution_timeout"
        except GraphRecursionError:
            status, reason = "limit_reached", "graph_step_limit"
        except RunLimit as error:
            status, reason = "limit_reached", str(error)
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
                    result=result,
                    duration_ms=elapsed_ms(started),
                )
            except Exception as error:
                # The next startup can recover a row if PostgreSQL was unavailable.
                logger.error(
                    "Could not finalize run %s (%s)", run.id, type(error).__name__
                )
