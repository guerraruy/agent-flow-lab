from typing import Annotated, Literal, NotRequired, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from pydantic import Field

from app.engine.contracts import Contract, JsonObject, Locale, ModelOperation
from app.engine.observation import RunContext, observed_node
from app.engine.registry import Edge, Preset, Scenario, WorkflowMetadata

OrderID = Annotated[
    str, Field(strict=True, min_length=8, max_length=8, pattern=r"^ORD-[0-9]{4}$")
]
OrderStatus = Literal["processing", "shipped", "delivered"]
OrderOutcome = Literal[
    "processing", "shipped", "delivered", "order_not_found", "unsupported"
]


class SupportInput(Contract):
    order_id: OrderID
    request_type: Literal["order_status", "delivery_status", "refund"]


class Order(Contract):
    order_id: OrderID
    status: OrderStatus


class Decision(Contract):
    action: Literal["get_order", "unsupported"]


class ReplyContext(Contract):
    request: SupportInput
    decision: Decision
    order: Order | None
    locale: Locale


class SupportResult(Contract):
    outcome: OrderOutcome
    message: str
    order: Order | None


class SupportState(TypedDict):
    input: JsonObject
    decision: NotRequired[JsonObject]
    order: NotRequired[JsonObject | None]
    result: NotRequired[JsonObject]


MESSAGES: dict[Locale, dict[OrderOutcome, str]] = {
    "en": {
        "processing": "Fictional order {order_id} is being prepared.",
        "shipped": "Fictional order {order_id} has shipped.",
        "delivered": "Fictional order {order_id} has been delivered.",
        "order_not_found": "Fictional order {order_id} could not be found.",
        "unsupported": "This demo can look up order and delivery status.",
    },
    "it": {
        "processing": "L’ordine fittizio {order_id} è in preparazione.",
        "shipped": "L’ordine fittizio {order_id} è stato spedito.",
        "delivered": "L’ordine fittizio {order_id} è stato consegnato.",
        "order_not_found": "L’ordine fittizio {order_id} non è stato trovato.",
        "unsupported": (
            "Questa demo può verificare lo stato di un ordine e della consegna."
        ),
    },
    "pt-BR": {
        "processing": "O pedido fictício {order_id} está sendo preparado.",
        "shipped": "O pedido fictício {order_id} foi enviado.",
        "delivered": "O pedido fictício {order_id} foi entregue.",
        "order_not_found": "O pedido fictício {order_id} não foi encontrado.",
        "unsupported": "Esta demonstração consulta o status de pedidos e entregas.",
    },
}


def choose_action(request: SupportInput) -> Decision:
    if request.request_type in {"order_status", "delivery_status"}:
        return Decision(action="get_order")
    return Decision(action="unsupported")


def compose_reply(context: ReplyContext) -> SupportResult:
    if context.decision.action == "unsupported":
        outcome = "unsupported"
    elif context.order is None:
        outcome = "order_not_found"
    else:
        outcome = context.order.status
    return SupportResult(
        outcome=outcome,
        order=context.order,
        message=MESSAGES[context.locale][outcome].format(
            order_id=context.request.order_id
        ),
    )


CLASSIFY = ModelOperation("classify_request", Decision, choose_action)
REPLY = ModelOperation("compose_reply", SupportResult, compose_reply)


def order_data(order: Order | None) -> JsonObject:
    return {"order": order.model_dump(mode="json") if order else None}


async def get_order(context: RunContext, order_id: str) -> Order | None:
    async def query() -> Order | None:
        async with context.store.pool.connection() as conn:
            row = await (
                await conn.execute(
                    "SELECT order_id, status FROM orders WHERE order_id = %s",
                    (order_id,),
                )
            ).fetchone()
        return Order.model_validate(row) if row else None

    return await context.observe(
        "database.query",
        "lookup_fictional_order",
        query,
        data={"order_id": order_id},
        output=lambda order: {"found": order is not None},
    )


@observed_node
async def classify(
    state: SupportState, runtime: Runtime[RunContext]
) -> dict[str, JsonObject]:
    request = SupportInput.model_validate(state["input"])
    decision = await runtime.context.decide(CLASSIFY, request)
    return {"decision": decision.model_dump(mode="json")}


async def select_path(
    state: SupportState,
    runtime: Runtime[RunContext],
) -> Literal["lookup_order", "respond"]:
    decision = Decision.model_validate(state["decision"])
    target = "lookup_order" if decision.action == "get_order" else "respond"
    await runtime.context.route("classify", target)
    return target


@observed_node
async def lookup_order(
    state: SupportState,
    runtime: Runtime[RunContext],
) -> JsonObject:
    request = SupportInput.model_validate(state["input"])
    order = await runtime.context.tool(
        "get_order",
        {"order_id": request.order_id},
        lambda: get_order(runtime.context, request.order_id),
        output=order_data,
    )
    return order_data(order)


@observed_node
async def respond(
    state: SupportState, runtime: Runtime[RunContext]
) -> dict[str, JsonObject]:
    raw_order = state.get("order")
    value = ReplyContext(
        request=SupportInput.model_validate(state["input"]),
        decision=Decision.model_validate(state["decision"]),
        order=Order.model_validate(raw_order) if raw_order else None,
        locale=runtime.context.locale,
    )
    result = await runtime.context.decide(REPLY, value)
    return {"result": result.model_dump(mode="json")}


def compile_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(SupportState, context_schema=RunContext)
    graph.add_node("classify", classify)
    graph.add_node("lookup_order", lookup_order)
    graph.add_node("respond", respond)
    graph.add_edge(START, "classify")
    graph.add_conditional_edges("classify", select_path)
    graph.add_edge("lookup_order", "respond")
    graph.add_edge("respond", END)
    return graph.compile(checkpointer=checkpointer)


SUPPORT = Scenario(
    input_model=SupportInput,
    result_model=SupportResult,
    compile_graph=compile_graph,
    max_models=6,
    max_tools=3,
    metadata=WorkflowMetadata(
        id="customer_support",
        title={
            "en": "Customer Support",
            "it": "Assistenza clienti",
            "pt-BR": "Suporte ao cliente",
        },
        nodes=["classify", "lookup_order", "respond"],
        edges=[
            Edge(source="classify", target="lookup_order"),
            Edge(source="classify", target="respond"),
            Edge(source="lookup_order", target="respond"),
        ],
        presets=[
            Preset(
                id="shipped_order",
                label={
                    "en": "Shipped order",
                    "it": "Ordine spedito",
                    "pt-BR": "Pedido enviado",
                },
                input={"order_id": "ORD-1001", "request_type": "order_status"},
            ),
            Preset(
                id="missing_order",
                label={
                    "en": "Missing order",
                    "it": "Ordine assente",
                    "pt-BR": "Pedido ausente",
                },
                input={"order_id": "ORD-9999", "request_type": "delivery_status"},
            ),
            Preset(
                id="unsupported_request",
                label={
                    "en": "Refund request",
                    "it": "Richiesta di rimborso",
                    "pt-BR": "Reembolso",
                },
                input={"order_id": "ORD-1001", "request_type": "refund"},
            ),
        ],
        input_schema=SupportInput.model_json_schema(),
        result_schema=SupportResult.model_json_schema(),
        allowed_tools=["get_order"],
    ),
)
