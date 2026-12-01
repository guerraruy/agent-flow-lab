import type { Locale } from "../../lib/catalogue";
import type { JsonValue } from "../../lib/execution-event";

export type RunStatus = "created" | "running" | "completed" | "failed" | "cancelled" | "limit_reached";
export type JsonObject = Record<string, JsonValue>;

export interface Run {
  id: string;
  workflow_id: string;
  locale: Locale;
  mode: "simulation";
  status: RunStatus;
  input: JsonObject;
  result: JsonObject | null;
  reason: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  cancel_requested: boolean;
}

export interface Workflow {
  id: string;
  title: Record<Locale, string>;
  nodes: string[];
  edges: { source: string; target: string }[];
  presets: { id: string; label: Record<Locale, string>; input: JsonObject }[];
  input_schema: { properties: {
    order_id: { pattern: string; maxLength: number };
    request_type: { enum: string[] };
  } };
}

export const supportId = "customer_support";

export function apiUrl(path: string) {
  const configured = process.env.NEXT_PUBLIC_API_URL;
  const origin = configured || `${window.location.protocol}//${window.location.hostname}:${process.env.NEXT_PUBLIC_API_PORT || "8000"}`;
  return origin.replace(/\/$/, "") + path;
}

export class ApiError extends Error {
  constructor(public status: number, public code: string | undefined, message: string) {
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
    throw new ApiError(response.status, body?.code, body?.message);
  }
  return response.status === 204 ? undefined as T : response.json();
}

export function running(run: Run | null) {
  return run?.status === "created" || run?.status === "running";
}
