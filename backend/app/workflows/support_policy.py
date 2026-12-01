"""Deterministic rules for the fictional retailer."""

from typing import Annotated, Literal

from pydantic import Field

from app.engine.contracts import Contract

OrderID = Annotated[str, Field(strict=True, pattern=r"^ORD-[0-9]{4}$")]
RequestType = Literal[
    "order_status",
    "delivery_status",
    "refund",
    "duplicate_payment",
    "cancellation",
    "missing_shipment",
    "other",
]
ShipmentStatus = Literal["pending", "in_transit", "delivered", "missing"]
PaymentStatus = Literal["unpaid", "paid", "duplicate"]
PolicyOutcome = Literal[
    "read_only",
    "eligible",
    "return_window_expired",
    "damage_not_confirmed",
    "not_delivered",
    "payment_not_refundable",
    "no_duplicate_payment",
    "cancellation_unavailable",
    "facts_unavailable",
]


class SupportInput(Contract):
    order_id: OrderID
    request_type: RequestType
    age_days: Annotated[int, Field(strict=True, ge=0, le=365)] | None = None
    shipment_status: ShipmentStatus | None = None
    payment_status: PaymentStatus | None = None
    damage_reason: Literal["damaged", "changed_mind"] = "damaged"


class Order(Contract):
    order_id: OrderID
    status: Literal["processing", "shipped", "delivered"]
    age_days: int = Field(ge=0, le=365)
    total_cents: int = Field(gt=0)


class Shipment(Contract):
    order_id: OrderID
    status: ShipmentStatus


class Payment(Contract):
    order_id: OrderID
    status: PaymentStatus


class Evidence(Contract):
    order: Order | None = None
    shipment: Shipment | None = None
    payment: Payment | None = None


def check_policy(request: SupportInput, evidence: Evidence) -> PolicyOutcome:
    match request.request_type:
        case "refund":
            if not evidence.order or not evidence.shipment or not evidence.payment:
                return "facts_unavailable"
            if evidence.order.age_days > 30:
                return "return_window_expired"
            if request.damage_reason != "damaged":
                return "damage_not_confirmed"
            if evidence.shipment.status != "delivered":
                return "not_delivered"
            if evidence.payment.status != "paid":
                return "payment_not_refundable"
        case "duplicate_payment":
            if not evidence.payment:
                return "facts_unavailable"
            if evidence.payment.status != "duplicate":
                return "no_duplicate_payment"
        case "cancellation":
            if not evidence.order or not evidence.shipment or not evidence.payment:
                return "facts_unavailable"
            if (
                evidence.order.status != "processing"
                or evidence.shipment.status != "pending"
                or evidence.payment.status != "unpaid"
            ):
                return "cancellation_unavailable"
        case _:
            return "read_only"
    return "eligible"


def refund_cents(order: Order, payment: Payment) -> int:
    # Each fictional capture equals the order total. Refund one capture and
    # retain the original when the payment was duplicated.
    captures = 2 if payment.status == "duplicate" else 1
    retained = order.total_cents if captures == 2 else 0
    return order.total_cents * captures - retained
