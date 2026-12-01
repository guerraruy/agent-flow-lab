import { terminal } from "./events";
import type { ExecutionEvent } from "../../lib/execution-event";

export type Component = ExecutionEvent["component"];
export type Selection = { kind: "node" | "component"; id: string } | { kind: "event"; sequence: number };

export function observe(events: ExecutionEvent[]) {
  const starts = new Map<string, ExecutionEvent>();
  const open = new Set<string>();
  const latest = new Map<string, ExecutionEvent>();
  let pause: ExecutionEvent | undefined;
  let end: ExecutionEvent | undefined;
  for (const event of events) {
    latest.set(event.component, event);
    if (event.node_id && event.type.startsWith("node.")) latest.set(event.node_id, event);
    if (event.type === "workflow.interrupted") pause = event;
    if (event.type === "workflow.resumed") pause = undefined;
    if (event.operation_id) {
      if (event.type.endsWith(".started")) {
        starts.set(event.operation_id, event);
        open.add(event.operation_id);
      } else {
        open.delete(event.operation_id);
      }
    }
    if (terminal(event)) end = event;
  }
  const last = events.at(-1);
  const recent = last ? events.filter((event) => Date.parse(last.timestamp) - Date.parse(event.timestamp) <= 12) : [];
  return { starts, open: end ? new Set<string>() : open, latest, pause, end, recent };
}

export type Observations = ReturnType<typeof observe>;

export function componentLink(event: ExecutionEvent, starts: Observations["starts"]): [Component, Component] | null {
  const parent = event.parent_operation_id && starts.get(event.parent_operation_id);
  if (parent) return [parent.component, event.component];
  // The checkpointer is observed when a save completes. No query start is reported.
  if (event.type === "checkpoint.saved") return ["langgraph", "postgresql"];
  if (event.component === "langgraph" && event.type === "node.started") return ["fastapi", "langgraph"];
  return null;
}
