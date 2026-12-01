import { CircleCheck, Hand, X } from "lucide-react";

import type { Copy, Locale } from "../../lib/catalogue";
import type { JsonValue } from "../../lib/execution-event";
import type { ApprovalDecision, JsonObject, PendingAction } from "./api";

export function money(cents: number, locale: Locale) {
  return new Intl.NumberFormat(locale, { style: "currency", currency: "EUR" }).format(cents / 100);
}

function operationLabel(action: PendingAction["action"], copy: Copy) {
  return action === "refund" ? copy.refund_operation : copy.cancel_order;
}

export function ApprovalPanel({ action, copy, locale, busy, decide }: {
  action: PendingAction; copy: Copy; locale: Locale; busy: boolean;
  decide: (decision: ApprovalDecision) => void;
}) {
  return (
    <section className="approval-panel" aria-labelledby="approval-heading">
      <div className="approval-heading">
        <span className="approval-icon"><Hand size={18} /></span>
        <div><h2 id="approval-heading">{copy.approvalTitle}</h2><p>{copy.approvalHelp}</p></div>
      </div>
      <dl className="support-facts">
        <div><dt>{copy.operation}</dt><dd>{operationLabel(action.action, copy)}</dd></div>
        <div><dt>{copy.orderId}</dt><dd><code>{action.order_id}</code></dd></div>
        <div><dt>{copy.amount}</dt><dd>{money(action.amount_cents, locale)}</dd></div>
      </dl>
      <div className="approval-actions">
        <button type="button" className="button secondary" disabled={busy} onClick={() => decide("reject")}><X size={15} />{copy.reject}</button>
        <button type="button" className="button primary" disabled={busy} onClick={() => decide("approve")}><CircleCheck size={16} />{copy.approve}</button>
      </div>
    </section>
  );
}

function record(value: JsonValue | undefined): JsonObject | null {
  return value && typeof value === "object" && !Array.isArray(value) ? value : null;
}

function localLabel(value: JsonValue | undefined, copy: Copy) {
  return typeof value === "string" && Object.hasOwn(copy, value) ? copy[value as keyof Copy] : null;
}

export function SupportFacts({ result, locale, copy }: { result: JsonObject; locale: Locale; copy: Copy }) {
  const order = record(result.order);
  const shipment = record(result.shipment);
  const payment = record(result.payment);
  const transaction = record(result.transaction);
  const rows = [
    [copy.orderId, typeof order?.order_id === "string" ? order.order_id : null],
    [copy.order_status, localLabel(order?.status, copy)],
    [copy.ageDays, typeof order?.age_days === "number" ? order.age_days.toLocaleString(locale) : null],
    [copy.orderTotal, typeof order?.total_cents === "number" ? money(order.total_cents, locale) : null],
    [copy.shipmentStatus, localLabel(shipment?.status === "pending" ? "shipment_pending" : shipment?.status, copy)],
    [copy.paymentStatus, localLabel(payment?.status, copy)],
    [copy.policy, localLabel(result.policy, copy)],
    [copy.humanDecision, result.approval === "approve" ? copy.approved : result.approval === "reject" ? copy.rejected : null],
    [copy.simulatedTransaction, transaction?.action === "refund" || transaction?.action === "cancel_order" ? operationLabel(transaction.action, copy) : null],
    [copy.amount, typeof transaction?.amount_cents === "number" ? money(transaction.amount_cents, locale) : null],
  ].filter(([, value]) => value !== null);
  return rows.length > 0 && <dl className="support-facts result-facts">
    {rows.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl>;
}
