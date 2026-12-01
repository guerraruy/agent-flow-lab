"use client";

import { Clock3, LockKeyhole, Radio, Send, ShieldCheck, X } from "lucide-react";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import type { Copy, Locale, WorkflowId } from "../../lib/catalogue";
import { api, ApiError } from "../workspace/api";

type State = "none" | "pending" | "approved" | "rejected" | "expired" | "revoked";
interface AccessStatus {
  state: State;
  notification: "sending" | "sent" | "unconfirmed" | null;
  retry_at: string | null;
  retry_ready: boolean;
  can_request: boolean;
  requests_available: boolean;
  grant: {
    remaining_executions: number;
    available_usd: string;
    expires_at: string;
  } | null;
  proposed: { validity_hours: number; executions: number; budget_usd: string };
  workflow_denials: Record<string, string | null>;
}

export function useAccess(locale: Locale, enabled: boolean, establish = false) {
  const [status, setStatus] = useState<AccessStatus>();
  const [failed, setFailed] = useState(false);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const mutation = useRef(0);
  const interval = status?.state === "pending" ? 5000
    : status?.state === "approved" || open ? 12000 : 0;

  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    let loading = false;
    async function read() {
      if (loading || document.hidden) return;
      clearTimeout(timer);
      loading = true;
      const version = mutation.current;
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]);
      try {
        let next;
        try {
          next = await api<AccessStatus>("/access/status", locale, { signal });
        } catch (error) {
          if (!(error instanceof ApiError) || error.status !== 401) throw error;
          if (!establish) throw error;
          await api("/session", locale, { method: "POST", signal });
          next = await api<AccessStatus>("/access/status", locale, { signal });
        }
        if (!controller.signal.aborted && version === mutation.current) {
          setStatus(next);
          setFailed(false);
        }
      } catch {
        if (!controller.signal.aborted && version === mutation.current) setFailed(true);
      } finally {
        loading = false;
        if (!controller.signal.aborted && interval) timer = setTimeout(read, interval);
      }
    }
    void read();
    document.addEventListener("visibilitychange", read);
    return () => {
      controller.abort();
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", read);
    };
  }, [enabled, establish, interval, locale, revision]);

  async function send(fallback: string, fields?: Record<string, string>) {
    if (busy) return;
    mutation.current++;
    setBusy(true);
    setError("");
    try {
      const updated = await api<AccessStatus>(fields ? "/access/requests" : "/access/requests/retry", locale, {
        method: "POST",
        body: fields && JSON.stringify(fields),
        signal: AbortSignal.timeout(12000),
      });
      setStatus(updated);
      setFailed(false);
    } catch (error) {
      setError(error instanceof ApiError && error.message ? error.message : fallback);
    } finally {
      mutation.current++;
      setRevision((value) => value + 1);
      setBusy(false);
    }
  }

  return { status, failed, open, setOpen, busy, error, send, refresh: () => setRevision((value) => value + 1) };
}

type Access = ReturnType<typeof useAccess>;

const stateCopy = {
  none: "accessRequest", pending: "accessPending", approved: "accessApproved",
  rejected: "accessRejected", expired: "accessExpired", revoked: "accessRevoked",
} as const;

export function denialText(copy: Copy, reason?: string | null) {
  switch (reason) {
    case "live_disabled": return copy.accessDisabled;
    case "grant_unavailable": return copy.accessGrantRequired;
    case "grant_execution_limit": return copy.accessExpired;
    case "monthly_budget": return copy.accessMonthly;
    case "grant_budget": return copy.accessGrantBudget;
    case "live_unconfigured":
    case "price_unverified":
    case "live_policy_unavailable":
    case "run_budget": return copy.accessLiveUnavailable;
    default: return "";
  }
}

function stateLabel(copy: Copy, status?: AccessStatus) {
  if (status?.notification === "unconfirmed") return copy.accessUnconfirmed;
  return copy[stateCopy[status?.state ?? "none"]];
}

export function AccessButton({ access, copy, onOpen }: { access: Access; copy: Copy; onOpen?: () => void }) {
  const approved = access.status?.state === "approved";
  const Icon = approved ? ShieldCheck : access.status?.state === "pending" ? Clock3 : LockKeyhole;
  return <button type="button" className="mode-lock access-trigger" data-approved={approved}
    aria-haspopup="dialog" onClick={() => { onOpen?.(); access.setOpen(true); }}>
    <Icon size={15} />{stateLabel(copy, access.status)}
  </button>;
}

const stateDetail = {
  pending: "accessPendingHelp", rejected: "accessRejectedHelp",
  expired: "accessExpiredHelp", revoked: "accessRevokedHelp",
} as const;

export function LiveAccessDialog({ access, copy, locale, workflow }: {
  access: Access; copy: Copy; locale: Locale; workflow?: WorkflowId;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const title = useId();
  const description = useId();
  const { open, status } = access;
  useEffect(() => {
    const element = dialog.current;
    if (open && element && !element.open) element.showModal();
    else if (!open && element?.open) element.close();
  }, [open]);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void access.send(copy.requestFailed, {
      full_name: String(data.get("full_name") ?? "").trim(),
      company: String(data.get("company") ?? "").trim(),
      linkedin: String(data.get("linkedin") ?? "").trim(),
    });
  }

  const grant = status?.grant;
  const state = status?.state ?? "none";
  const denial = workflow ? status?.workflow_denials[workflow] : Object.values(status?.workflow_denials ?? {})
    .find((reason, _, all) => reason && all.every(Boolean));
  const waitUntil = status?.retry_at && new Date(status.retry_at);
  const date = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" });
  const currency = new Intl.NumberFormat(locale, { style: "currency", currency: "USD", maximumFractionDigits: 4 });

  return <dialog ref={dialog} className="access-dialog" aria-labelledby={title} aria-describedby={description}
    onClose={() => access.setOpen(false)}>
    <div className="access-sheet">
      <div className="access-dialog-top">
        <span className="access-icon"><Radio size={23} /></span>
        <button type="button" className="access-close" aria-label={copy.accessClose}
          onClick={() => access.setOpen(false)}><X size={21} /></button>
      </div>
      <h2 id={title}>{copy.accessTitle}</h2>
      <p id={description}>{copy.accessIntro}</p>

      <div className="access-status" aria-live="polite">
        {!status && <p>{access.failed ? copy.accessConnection : copy.connecting}</p>}
        {state !== "none" && <>
          <strong data-state={state}>{stateLabel(copy, status)}</strong>
          {state !== "approved" && <p>{status?.notification === "unconfirmed"
            ? copy.accessUnconfirmedHelp : status?.notification === "sending"
              ? copy.accessSending : copy[stateDetail[state]]}</p>}
        </>}
        {status && !status.requests_available && state !== "approved" && <p>{copy.accessRequestsUnavailable}</p>}
        {status && access.failed && <p>{copy.accessConnection}</p>}
        {denial && (state === "approved" || (state === "none" && status?.requests_available
          && denial !== "grant_unavailable")) && <p>{denialText(copy, denial)}</p>}
      </div>

      {grant && <dl className="access-limits">
        <div><dt>{copy.accessRuns}</dt><dd>{grant.remaining_executions.toLocaleString(locale)}</dd></div>
        <div><dt>{copy.accessBudget}</dt><dd>{currency.format(Number(grant.available_usd))}</dd></div>
        <div><dt>{copy.accessExpiry}</dt><dd><time dateTime={grant.expires_at}>{date.format(new Date(grant.expires_at))}</time></dd></div>
      </dl>}
      {access.error && <p className="access-error" role="alert">{access.error}</p>}
      {state === "pending" && waitUntil && <>
        {!status?.retry_ready ? <p>{copy.accessRetryAfter} <time dateTime={waitUntil.toISOString()}>
          {waitUntil.toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit", second: "2-digit" })}</time></p>
          : <button className="button secondary" type="button" disabled={access.busy}
            onClick={() => void access.send(copy.requestFailed)}>{copy.accessRetry}</button>}
      </>}
      {status?.can_request && <form className="access-form" onSubmit={submit}
        onInvalid={(event) => {
          if (event.target instanceof HTMLInputElement) event.target.setCustomValidity(copy.checkInputs);
        }}
        onInput={(event) => {
          if (event.target instanceof HTMLInputElement) event.target.setCustomValidity("");
        }}>
        <dl className="access-proposal" aria-label={copy.accessProposed}>
          <div><dt>{copy.accessValidity}</dt><dd>{new Intl.NumberFormat(locale, {
            style: "unit", unit: "hour", unitDisplay: "short",
          }).format(status.proposed.validity_hours)}</dd></div>
          <div><dt>{copy.accessRunLimit}</dt><dd>{status.proposed.executions.toLocaleString(locale)}</dd></div>
          <div><dt>{copy.accessBudgetLimit}</dt><dd>{currency.format(Number(status.proposed.budget_usd))}</dd></div>
        </dl>
        <div className="access-fields">
          <label>{copy.accessName}<input name="full_name" autoComplete="name" required maxLength={100} /></label>
          <label>{copy.accessCompany}<input name="company" autoComplete="organization" required maxLength={100} /></label>
        </div>
        <label>{copy.accessLinkedIn}<input name="linkedin" type="url" maxLength={240}
          placeholder="https://www.linkedin.com/in/…" /></label>
        <p className="access-privacy">{copy.accessPrivacy}</p>
        <button className="button primary" disabled={access.busy || access.failed}>
          <Send size={16} />{access.busy ? copy.accessSending : copy.accessSubmit}
        </button>
      </form>}
      {state !== "none" && !status?.can_request && <button className="button secondary access-done"
        type="button" onClick={() => access.setOpen(false)}>{copy.accessClose}</button>}
    </div>
  </dialog>;
}

export function HomeLiveAccess({ copy, locale }: { copy: Copy; locale: Locale }) {
  const [activated, activate] = useState(false);
  const access = useAccess(locale, activated, true);
  return <>
    <AccessButton access={access} copy={copy} onOpen={() => activate(true)} />
    <LiveAccessDialog access={access} copy={copy} locale={locale} />
  </>;
}
