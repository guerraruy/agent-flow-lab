import asyncio
from typing import Annotated, Literal, NotRequired, TypedDict
from uuid import uuid4

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import Field

from app.engine.contracts import (
    Approval,
    ApprovalDecision,
    Contract,
    EventDetails,
    JsonObject,
    Locale,
    ModelOperation,
    PendingAction,
    RecordedAction,
)
from app.engine.observation import RunContext, current_invocation, observed_node
from app.engine.registry import Edge, Preset, Scenario, WorkflowMetadata
from app.integrations.support_mcp import LookupResult
from app.workflows.support_messages import MESSAGES, Outcome
from app.workflows.support_policy import (
    Evidence,
    Order,
    Payment,
    PolicyOutcome,
    Shipment,
    SupportInput,
    check_policy,
    refund_cents,
)

ReadTool = Literal["get_order", "get_shipment", "get_payment_status"]


class Decision(Contract):
    action: Literal["get_order", "unsupported"]


class ToolSelection(Contract):
    shipment: bool
    payment: bool


class SelectionContext(Contract):
    request: SupportInput
    order: Order | None


class ReplyContext(Contract):
    request: SupportInput
    decision: Decision
    evidence: Evidence
    locale: Locale
    policy: PolicyOutcome | None
    approval: ApprovalDecision | None
    transaction: RecordedAction | None


class ReplyMessage(Contract):
    message: Annotated[str, Field(min_length=1, max_length=1000)]


class SupportResult(Evidence):
    outcome: Outcome
    message: str
    policy: PolicyOutcome | None
    approval: ApprovalDecision | None
    transaction: RecordedAction | None


class SupportState(TypedDict):
    input: JsonObject
    decision: NotRequired[JsonObject]
    tools: NotRequired[JsonObject]
    order: NotRequired[JsonObject | None]
    shipment: NotRequired[JsonObject | None]
    payment: NotRequired[JsonObject | None]
    policy: NotRequired[PolicyOutcome]
    proposal: NotRequired[JsonObject]
    approval: NotRequired[ApprovalDecision]
    transaction: NotRequired[JsonObject]
    result: NotRequired[JsonObject]


SHIPMENT_OUTCOMES: dict[str, Outcome] = {
    "pending": "shipment_pending",
    "in_transit": "shipped",
    "delivered": "delivered",
    "missing": "shipment_missing",
}


def choose_action(request: SupportInput) -> Decision:
    return Decision(
        action="unsupported" if request.request_type == "other" else "get_order"
    )


def choose_tools(context: SelectionContext) -> ToolSelection:
    request = context.request.request_type
    return ToolSelection(
        shipment=context.order is not None
        and request
        in {
            "delivery_status",
            "missing_shipment",
            "refund",
            "cancellation",
        },
        payment=context.order is not None
        and request
        in {
            "refund",
            "duplicate_payment",
            "cancellation",
        },
    )


def support_outcome(context: ReplyContext) -> Outcome:
    evidence = context.evidence
    if context.decision.action == "unsupported":
        outcome = "unsupported"
    elif evidence.order is None:
        outcome = "order_not_found"
    elif context.transaction:
        outcome = "recorded"
    elif context.approval == "reject":
        outcome = "rejected"
    elif context.policy not in (None, "read_only"):
        outcome = "ineligible"
    elif context.request.request_type in {"delivery_status", "missing_shipment"}:
        outcome = (
            SHIPMENT_OUTCOMES[evidence.shipment.status]
            if evidence.shipment
            else "shipment_unavailable"
        )
    else:
        outcome = evidence.order.status
    return outcome


CLASSIFY = ModelOperation(
    "classify_request",
    Decision,
    choose_action,
    "Route by the request_type field. For order_status, delivery_status, refund, "
    "duplicate_payment, cancellation, or missing_shipment, return action=get_order "
    "to look up the supplied order ID. For request_type=other, return "
    "action=unsupported. This is a fictional retailer. Eligibility and order "
    "existence are checked after lookup.",
)
SELECT = ModelOperation(
    "select_read_tools",
    ToolSelection,
    choose_tools,
    "Select shipment information for delivery or missing shipment questions. Select "
    "payment information for duplicate payments. For refunds and cancellations, read "
    "shipment and payment evidence to support the policy check. Select neither if the "
    "order is missing. The graph will execute the selected read-only tools.",
    function=True,
)


class ReplyRequest(ReplyContext):
    outcome: Outcome


def reply_message(value: ReplyRequest) -> ReplyMessage:
    return ReplyMessage(
        message=MESSAGES[value.locale][value.outcome].format(
            order_id=value.request.order_id
        )
    )


REPLY = ModelOperation(
    "compose_reply",
    ReplyMessage,
    reply_message,
    "Write one concise customer-facing reply based on the supplied outcome, evidence "
    "and policy. Say that any recorded action was fictional and moved no real money. "
    "Only mention a transaction action or amount if it appears in the supplied data.",
)


def evidence_for(state: SupportState) -> Evidence:
    return Evidence.model_validate(
        {
            "order": state.get("order"),
            "shipment": state.get("shipment"),
            "payment": state.get("payment"),
        }
    )


async def read_record[T: Contract](
    context: RunContext,
    tool: ReadTool,
    order_id: str,
    record_type: type[T],
) -> T | None:
    arguments = {"order_id": order_id}

    async def call() -> T | None:
        async def exchange() -> T | None:
            async with asyncio.timeout(7):
                response = await context.mcp.call_tool(tool, arguments)
            if response.isError:
                raise RuntimeError("Retailer MCP lookup failed")
            result = LookupResult.model_validate(response.structuredContent)
            invocation = current_invocation.get()
            # This span was measured inside the MCP server and returned with
            # the result. It is emitted only after the actual query succeeded.
            await context.emit(
                EventDetails(
                    type="database.query.completed",
                    component="postgresql",
                    status="completed",
                    node_id=invocation.node_id if invocation else None,
                    operation_id=uuid4(),
                    parent_operation_id=invocation.operation_id if invocation else None,
                    duration_ms=result.database.duration_ms,
                    data={
                        "operation": tool,
                        "order_id": order_id,
                        "found": result.record is not None,
                        "started_at": result.database.started_at.isoformat(),
                    },
                )
            )
            if result.record is None:
                return None
            if result.record.get("order_id") != order_id:
                raise ValueError("MCP record does not match the requested order")
            return record_type.model_validate(result.record)

        return await context.observe(
            "mcp.tool",
            tool,
            exchange,
            data={"method": "tools/call", "transport": "stdio", "arguments": arguments},
            output=lambda value: {
                "record": value.model_dump(mode="json") if value else None
            },
        )

    return await context.tool(
        tool,
        arguments,
        call,
        component="mcp_client",
        output=lambda value: {
            "record": value.model_dump(mode="json") if value else None
        },
    )


async def get_order(context: RunContext, order_id: str) -> Order | None:
    return await read_record(context, "get_order", order_id, Order)


@observed_node
async def classify(state: SupportState, runtime: Runtime[RunContext]) -> JsonObject:
    decision = await runtime.context.decide(
        CLASSIFY, SupportInput.model_validate(state["input"])
    )
    return {"decision": decision.model_dump(mode="json")}


@observed_node
async def lookup_order(state: SupportState, runtime: Runtime[RunContext]) -> JsonObject:
    request = SupportInput.model_validate(state["input"])
    order = await get_order(runtime.context, request.order_id)
    if order and request.age_days is not None:
        order = order.model_copy(update={"age_days": request.age_days})
    return {"order": order.model_dump(mode="json") if order else None}


@observed_node
async def select_tools(state: SupportState, runtime: Runtime[RunContext]) -> JsonObject:
    context = SelectionContext(
        request=SupportInput.model_validate(state["input"]),
        order=evidence_for(state).order,
    )
    decision = await runtime.context.decide(SELECT, context)
    return {"tools": decision.model_dump(mode="json")}


@observed_node
async def lookup_shipment(
    state: SupportState, runtime: Runtime[RunContext]
) -> JsonObject:
    request = SupportInput.model_validate(state["input"])
    shipment = await read_record(
        runtime.context, "get_shipment", request.order_id, Shipment
    )
    if shipment and request.shipment_status is not None:
        shipment = shipment.model_copy(update={"status": request.shipment_status})
    return {"shipment": shipment.model_dump(mode="json") if shipment else None}


@observed_node
async def lookup_payment(
    state: SupportState, runtime: Runtime[RunContext]
) -> JsonObject:
    request = SupportInput.model_validate(state["input"])
    payment = await read_record(
        runtime.context, "get_payment_status", request.order_id, Payment
    )
    if payment and request.payment_status is not None:
        payment = payment.model_copy(update={"status": request.payment_status})
    return {"payment": payment.model_dump(mode="json") if payment else None}


async def evaluate_policy(
    state: SupportState, context: RunContext, operation: str
) -> PolicyOutcome:
    request = SupportInput.model_validate(state["input"])
    evidence = evidence_for(state)

    async def evaluate() -> PolicyOutcome:
        return check_policy(request, evidence)

    return await context.tool(
        operation,
        {"request": state["input"], "facts": evidence.model_dump(mode="json")},
        evaluate,
        output=lambda policy: {"policy": policy},
    )


@observed_node
async def validate_policy(
    state: SupportState, runtime: Runtime[RunContext]
) -> JsonObject:
    return {"policy": await evaluate_policy(state, runtime.context, "check_policy")}


def action_coordinates(
    state: SupportState,
) -> tuple[Literal["refund", "cancel_order"], str, int]:
    request = SupportInput.model_validate(state["input"])
    if request.request_type == "cancellation":
        return "cancel_order", request.order_id, 0
    evidence = evidence_for(state)
    if not evidence.order or not evidence.payment:
        raise ValueError("Refund requires order and payment data")
    return "refund", request.order_id, refund_cents(evidence.order, evidence.payment)


@observed_node
async def propose_action(
    state: SupportState, runtime: Runtime[RunContext]
) -> JsonObject:
    async def calculate() -> PendingAction:
        action, target, amount = action_coordinates(state)
        return PendingAction(
            id=uuid4(), action=action, order_id=target, amount_cents=amount
        )

    proposal = await runtime.context.tool(
        "prepare_operation",
        {"order_id": state["input"]["order_id"]},
        calculate,
        output=lambda value: value.model_dump(mode="json"),
    )
    return {"proposal": proposal.model_dump(mode="json")}


@observed_node
async def await_approval(
    state: SupportState, runtime: Runtime[RunContext]
) -> JsonObject:
    proposal = PendingAction.model_validate(state["proposal"])
    decision = Approval.model_validate(interrupt(proposal.model_dump(mode="json")))
    if decision.action_id != proposal.id:
        raise ValueError("Decision does not match the checkpoint proposal")
    return {"approval": decision.decision}


@observed_node
async def record_action(
    state: SupportState, runtime: Runtime[RunContext]
) -> JsonObject:
    context = runtime.context
    proposal = PendingAction.model_validate(state["proposal"])
    policy = await evaluate_policy(state, context, "revalidate_policy")
    coordinates = (proposal.action, proposal.order_id, proposal.amount_cents)
    if (
        state.get("approval") != "approve"
        or policy != "eligible"
        or coordinates != action_coordinates(state)
    ):
        raise ValueError("Approved action no longer matches policy")

    async def record() -> RecordedAction:
        return await context.observe(
            "database.query",
            "record_simulated_action",
            lambda: context.store.record_action(context.run_id, proposal),
            data={"action_id": str(proposal.id)},
            output=lambda value: value.model_dump(mode="json"),
        )

    transaction = await context.tool(
        "record_simulated_action",
        proposal.model_dump(mode="json"),
        record,
        output=lambda value: value.model_dump(mode="json"),
    )
    return {"transaction": transaction.model_dump(mode="json")}


@observed_node
async def respond(state: SupportState, runtime: Runtime[RunContext]) -> JsonObject:
    value = ReplyContext(
        request=SupportInput.model_validate(state["input"]),
        decision=Decision.model_validate(state["decision"]),
        evidence=evidence_for(state),
        locale=runtime.context.locale,
        policy=state.get("policy"),
        approval=state.get("approval"),
        transaction=state.get("transaction"),
    )
    outcome = support_outcome(value)
    reply = await runtime.context.decide(
        REPLY, ReplyRequest(**value.model_dump(), outcome=outcome)
    )
    result = SupportResult(
        **value.evidence.model_dump(),
        outcome=outcome,
        message=reply.message,
        policy=value.policy,
        approval=value.approval,
        transaction=value.transaction,
    )
    return {"result": result.model_dump(mode="json")}


NODES = (
    classify,
    lookup_order,
    select_tools,
    lookup_shipment,
    lookup_payment,
    validate_policy,
    propose_action,
    await_approval,
    record_action,
    respond,
)
PATHS = {
    "classify": ["lookup_order", "respond"],
    "lookup_order": ["select_tools"],
    "select_tools": ["lookup_shipment", "lookup_payment", "validate_policy", "respond"],
    "lookup_shipment": ["lookup_payment", "validate_policy"],
    "lookup_payment": ["validate_policy"],
    "validate_policy": ["propose_action", "respond"],
    "propose_action": ["await_approval"],
    "await_approval": ["record_action", "respond"],
    "record_action": ["respond"],
}


def next_node(source: str, choices: list[str]):
    async def choose(state: SupportState, runtime: Runtime[RunContext]) -> str:
        target = choices[0]
        if source == "classify" and state["decision"]["action"] == "unsupported":
            target = "respond"
        elif source in {"select_tools", "lookup_shipment"}:
            tools = ToolSelection.model_validate(state["tools"])
            if not state["order"]:
                target = "respond"
            elif source == "select_tools" and tools.shipment:
                target = "lookup_shipment"
            else:
                target = "lookup_payment" if tools.payment else "validate_policy"
        elif source == "validate_policy" and state["policy"] != "eligible":
            target = "respond"
        elif source == "await_approval" and state["approval"] == "reject":
            target = "respond"
        return await runtime.context.route(source, target)

    return choose


def compile_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    graph = StateGraph(SupportState, context_schema=RunContext)
    for node in NODES:
        graph.add_node(node.__name__, node)
    graph.add_edge(START, "classify")
    for source, choices in PATHS.items():
        graph.add_conditional_edges(source, next_node(source, choices), choices)
    graph.add_edge("respond", END)
    return graph.compile(checkpointer=checkpointer)


SUPPORT = Scenario(
    input_model=SupportInput,
    result_model=SupportResult,
    compile_graph=compile_graph,
    max_models=6,
    max_tools=7,
    metadata=WorkflowMetadata(
        id="customer_support",
        title={
            "en": "Customer Support",
            "it": "Assistenza clienti",
            "pt-BR": "Suporte ao cliente",
        },
        nodes=[node.__name__ for node in NODES],
        edges=[
            Edge(source=source, target=target)
            for source, targets in PATHS.items()
            for target in targets
        ],
        presets=[
            Preset(
                id="shipped_order",
                label={
                    "en": "Where is my delivery?",
                    "it": "Dov’è la consegna?",
                    "pt-BR": "Onde está minha entrega?",
                },
                input={"order_id": "ORD-1001", "request_type": "delivery_status"},
            ),
            Preset(
                id="damaged_item",
                label={
                    "en": "Damaged item refund",
                    "it": "Rimborso per articolo danneggiato",
                    "pt-BR": "Reembolso por item danificado",
                },
                input={"order_id": "ORD-1003", "request_type": "refund"},
            ),
            Preset(
                id="duplicate_payment",
                label={
                    "en": "Duplicate payment",
                    "it": "Pagamento duplicato",
                    "pt-BR": "Pagamento duplicado",
                },
                input={"order_id": "ORD-1001", "request_type": "duplicate_payment"},
            ),
            Preset(
                id="cancellation",
                label={
                    "en": "Cancel before dispatch",
                    "it": "Annullamento prima della spedizione",
                    "pt-BR": "Cancelar antes do envio",
                },
                input={"order_id": "ORD-1002", "request_type": "cancellation"},
            ),
            Preset(
                id="missing_shipment",
                label={
                    "en": "Missing shipment",
                    "it": "Spedizione smarrita",
                    "pt-BR": "Envio extraviado",
                },
                input={
                    "order_id": "ORD-1001",
                    "request_type": "missing_shipment",
                    "shipment_status": "missing",
                },
            ),
        ],
        input_schema=SupportInput.model_json_schema(),
        result_schema=SupportResult.model_json_schema(),
        allowed_tools=[
            "get_order",
            "get_shipment",
            "get_payment_status",
            "check_policy",
            "prepare_operation",
            "revalidate_policy",
            "record_simulated_action",
        ],
    ),
)
