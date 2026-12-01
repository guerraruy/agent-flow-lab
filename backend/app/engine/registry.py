from collections.abc import Callable
from dataclasses import dataclass

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph

from app.engine.contracts import Contract, JsonObject, Locale


class Edge(Contract):
    source: str
    target: str


class Preset(Contract):
    id: str
    label: dict[Locale, str]
    input: JsonObject


class WorkflowMetadata(Contract):
    id: str
    title: dict[Locale, str]
    nodes: list[str]
    edges: list[Edge]
    presets: list[Preset]
    input_schema: JsonObject
    result_schema: JsonObject
    allowed_tools: list[str]


@dataclass(frozen=True)
class Scenario:
    metadata: WorkflowMetadata
    input_model: type[Contract]
    result_model: type[Contract]
    compile_graph: Callable[[BaseCheckpointSaver], CompiledStateGraph]
    max_models: int
    max_tools: int
