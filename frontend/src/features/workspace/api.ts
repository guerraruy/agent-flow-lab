import type { launchId, plannerId, qualityId, supportId, Locale } from "../../lib/catalogue";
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
  constructor(public status: number, public code: string | undefined, message: string, public reason?: string) {
    super(message);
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

export function running(run: Run | null) {
  return run?.status === "created" || run?.status === "running";
}
