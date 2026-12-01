"""Localized fictional retailer replies."""

from typing import Literal

from app.engine.contracts import Locale

Outcome = Literal[
    "processing",
    "shipped",
    "delivered",
    "order_not_found",
    "unsupported",
    "shipment_pending",
    "shipment_missing",
    "shipment_unavailable",
    "ineligible",
    "rejected",
    "recorded",
]

MESSAGES: dict[Locale, dict[Outcome, str]] = {
    "en": {
        "processing": "Fictional order {order_id} is being prepared.",
        "shipped": "Fictional order {order_id} has shipped.",
        "delivered": "Fictional order {order_id} has been delivered.",
        "order_not_found": "Fictional order {order_id} could not be found.",
        "unsupported": (
            "Choose a supported order, delivery, refund or cancellation request."
        ),
        "shipment_pending": "The shipment for {order_id} is awaiting dispatch.",
        "shipment_missing": (
            "The shipment for {order_id} is marked missing. The retailer would "
            "investigate the delivery."
        ),
        "shipment_unavailable": "Shipment information for {order_id} is unavailable.",
        "ineligible": "The fictional retailer’s policy does not allow this request.",
        "rejected": (
            "The proposed operation was declined. The order and payment are unchanged."
        ),
        "recorded": (
            "The approved operation was recorded for this simulation. No real "
            "money moved."
        ),
    },
    "it": {
        "processing": "L’ordine fittizio {order_id} è in preparazione.",
        "shipped": "L’ordine fittizio {order_id} è stato spedito.",
        "delivered": "L’ordine fittizio {order_id} è stato consegnato.",
        "order_not_found": "L’ordine fittizio {order_id} non è stato trovato.",
        "unsupported": (
            "Scegli una richiesta supportata su ordini, consegne, rimborsi o "
            "annullamenti."
        ),
        "shipment_pending": "La spedizione per {order_id} è in attesa di partenza.",
        "shipment_missing": (
            "La spedizione per {order_id} risulta smarrita. Il rivenditore "
            "verificherebbe la consegna."
        ),
        "shipment_unavailable": (
            "Le informazioni sulla spedizione per {order_id} non sono disponibili."
        ),
        "ineligible": (
            "La politica del rivenditore fittizio non consente questa richiesta."
        ),
        "rejected": (
            "L’operazione proposta è stata rifiutata. L’ordine e il pagamento sono "
            "invariati."
        ),
        "recorded": (
            "L’operazione approvata è stata registrata per la simulazione. Nessun "
            "denaro reale è stato trasferito."
        ),
    },
    "pt-BR": {
        "processing": "O pedido fictício {order_id} está sendo preparado.",
        "shipped": "O pedido fictício {order_id} foi enviado.",
        "delivered": "O pedido fictício {order_id} foi entregue.",
        "order_not_found": "O pedido fictício {order_id} não foi encontrado.",
        "unsupported": (
            "Escolha uma solicitação de pedido, entrega, reembolso ou cancelamento "
            "compatível."
        ),
        "shipment_pending": "O envio do pedido {order_id} aguarda despacho.",
        "shipment_missing": (
            "O envio do pedido {order_id} consta como extraviado. A loja "
            "investigaria a entrega."
        ),
        "shipment_unavailable": (
            "As informações de envio do pedido {order_id} estão indisponíveis."
        ),
        "ineligible": "A política da loja fictícia não permite essa solicitação.",
        "rejected": (
            "A operação proposta foi recusada. O pedido e o pagamento continuam iguais."
        ),
        "recorded": (
            "A operação aprovada foi registrada na simulação. Nenhum dinheiro real "
            "foi movimentado."
        ),
    },
}
