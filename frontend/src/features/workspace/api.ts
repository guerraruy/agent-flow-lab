import type { launchId, plannerId, qualityId, supportId, Locale, WorkflowId } from "../../lib/catalogue";
import type { JsonValue } from "../../lib/execution-event";

export type RunStatus = "created" | "running" | "awaiting_approval" | "completed" | "failed" | "cancelled" | "limit_reached";
export type JsonObject = Record<string, JsonValue>;

export type ApprovalDecision = "approve" | "reject";

export interface PendingAction {
  id: string;
  action: "refund" | "cancel_order";
  order_id: string;
  amount_cents: number;
  currency: "EUR";
}

export interface Run {
  id: string;
  workflow_id: string;
  locale: Locale;
  mode: "simulation" | "live";
  status: RunStatus;
  input: JsonObject;
  result: JsonObject | null;
  reason: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  cancel_requested: boolean;
  pending_action: PendingAction | null;
  revision: number;
}

interface WorkflowMetadata {
  title: Record<Locale, string>;
  nodes: string[];
  edges: { source: string; target: string }[];
  presets: { id: string; label: Record<Locale, string>; input: JsonObject }[];
}

interface SupportWorkflow extends WorkflowMetadata {
  id: typeof supportId;
  input_schema: { properties: {
    order_id: { pattern: string; maxLength: number };
    request_type: { enum: string[] };
    age_days: { anyOf: [{ minimum: number; maximum: number }, { type: "null" }] };
    shipment_status: { anyOf: [{ enum: string[] }, { type: "null" }] };
    payment_status: { anyOf: [{ enum: string[] }, { type: "null" }] };
    damage_reason: { enum: string[] };
  } };
}

export const launchFields = ["price_eur", "demand_percent", "investment_eur", "monthly_cost_eur"] as const;

export interface LaunchWorkflow extends WorkflowMetadata {
  id: typeof launchId;
  input_schema: { properties: Record<(typeof launchFields)[number], { minimum: number; maximum: number }> };
}

export interface QualityWorkflow extends WorkflowMetadata {
  id: typeof qualityId;
  input_schema: { properties: {
    goal: { maxLength: number };
    threshold: { minimum: number; maximum: number };
    max_iterations: { minimum: number; maximum: number };
  } };
}

export const plannerFields = ["budget_eur", "deadline_days", "team_size"] as const;

export interface PlannerWorkflow extends WorkflowMetadata {
  id: typeof plannerId;
  input_schema: { properties: Record<(typeof plannerFields)[number], { minimum: number; maximum: number }>
    & { objective: { enum: string[] } } };
}

export type Workflow = SupportWorkflow | LaunchWorkflow | QualityWorkflow | PlannerWorkflow;

export function apiUrl(path: string) {
  const configured = process.env.NEXT_PUBLIC_API_URL;
  const origin = configured || `${window.location.protocol}//${window.location.hostname}:${process.env.NEXT_PUBLIC_API_PORT || "8000"}`;
  return origin.replace(/\/$/, "") + path;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string | undefined;
  readonly reason?: string;

  constructor(status: number, code: string | undefined, message: string, reason?: string) {
    super(message);
    this.status = status;
    this.code = code;
    this.reason = reason;
  }
}

export async function api<T>(path: string, locale: Locale, options: RequestInit = {}): Promise<T> {
  const response = await fetch(apiUrl(path), {
    ...options,
    credentials: "include",
    cache: "no-store",
    headers: {
      "Accept-Language": locale,
      ...(options.body ? { "Content-Type": "application/json" } : {}),
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, body?.code, body?.message, body?.reason);
  }
  return response.status === 204 ? undefined as T : response.json();
}

function waitForRetry(delay: number, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", cancel);
      resolve();
    }, delay);
    function cancel() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener("abort", cancel, { once: true });
  });
}

async function retryStartup<T>(request: () => Promise<T>, signal: AbortSignal, retryable: (error: unknown) => boolean) {
  let delay = 1000;
  for (;;) {
    signal.throwIfAborted();
    try {
      return await request();
    } catch (error) {
      signal.throwIfAborted();
      if (!retryable(error)) throw error;
      await waitForRetry(delay, signal);
      delay = Math.min(delay * 2, 8000);
    }
  }
}

function transientReadError(error: unknown) {
  return error instanceof TypeError || (error instanceof ApiError && [502, 503, 504].includes(error.status));
}

export async function loadWorkspace(id: WorkflowId, locale: Locale, cancellation: AbortSignal) {
  const deadline = new AbortController();
  const timeout = setTimeout(() => deadline.abort(new DOMException("Workspace startup timed out", "TimeoutError")), 90_000);
  const signal = AbortSignal.any([cancellation, deadline.signal]);
  const options = { signal };
  try {
    const catalogue = await retryStartup(() => api<Workflow[]>("/workflows", locale, options), signal, transientReadError);
    const scenario = catalogue.find((entry) => entry.id === id);
    if (!scenario?.presets.length) throw new Error("Missing scenario configuration");
    // Retry an explicit application-level failure. A transport error can leave a POST's outcome unknown.
    await retryStartup(() => api("/session", locale, { ...options, method: "POST" }), signal,
      (error) => error instanceof ApiError && error.status === 503 && error.code === "database_unavailable");
    const ownRuns = await retryStartup(() => api<Run[]>(`/runs?workflow_id=${id}`, locale, options), signal, transientReadError);
    signal.throwIfAborted();
    return { scenario, ownRuns };
  } finally {
    clearTimeout(timeout);
  }
}

export function running(run: Run | null) {
  return run?.status === "created" || run?.status === "running";
}
