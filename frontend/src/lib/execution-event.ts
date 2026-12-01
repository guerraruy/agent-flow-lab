export type JsonValue =
  | string
  | number
  | boolean
  | null
  | JsonValue[]
  | { [key: string]: JsonValue };

export type ExecutionEventType =
  | `workflow.${"started" | "interrupted" | "resumed" | "completed" | "failed" | "cancel_requested" | "cancelled" | "limit_reached"}`
  | `${"node" | "model" | "tool" | "mcp.tool" | "database.query"}.${"started" | "completed" | "failed" | "cancelled"}`
  | "node.interrupted"
  | "state.updated"
  | "route.selected"
  | "checkpoint.saved"
  | "retry.scheduled"
  | `budget.${"reserved" | "denied"}`;

export interface ExecutionEvent {
  run_id: string;
  sequence: number;
  timestamp: string;
  type: ExecutionEventType;
  mode: "simulation" | "live";
  component: "fastapi" | "langgraph" | "simulation_model" | "openai" | "python_tools" | "pandas" | "numpy" | "mcp_client" | "mcp_server" | "postgresql";
  status: "running" | "awaiting_approval" | "completed" | "failed" | "cancelled" | "limit_reached" | null;
  node_id: string | null;
  operation_id: string | null;
  parent_operation_id: string | null;
  duration_ms: number | null;
  data: Record<string, JsonValue>;
}
