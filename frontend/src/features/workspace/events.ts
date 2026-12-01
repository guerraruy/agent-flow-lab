import type { ExecutionEvent } from "../../lib/execution-event";

export const speeds = { slow: 2, normal: 1, fast: 0.35, immediate: 0 };
export type Speed = keyof typeof speeds;

export interface EventStore {
  events: ExecutionEvent[];
  visible: number;
}

export const emptyStore: EventStore = { events: [], visible: 0 };

type Action =
  | { type: "reset" }
  | { type: "receive"; event: ExecutionEvent; historical?: boolean }
  | { type: "advance"; to: number };

export function eventReducer(state: EventStore, action: Action): EventStore {
  switch (action.type) {
    case "reset": return emptyStore;
    case "receive": return appendEvent(state.events, action.event)
      ? { events: [...state.events, action.event], visible: action.historical ? action.event.sequence : state.visible } : state;
    case "advance": return { ...state, visible: Math.max(state.visible, Math.min(action.to, state.events.length)) };
  }
}

export function appendEvent(events: ExecutionEvent[], event: ExecutionEvent) {
  const last = events.at(-1);
  return last ? event.run_id === last.run_id && event.sequence === last.sequence + 1 : event.sequence === 1;
}

// Group adjacent simultaneous starts and checkpoint/update bursts. Preserve their order and
// keep each start open until its matching end appears, including overlapping operations.
export function presentationStep(events: ExecutionEvent[], visible: number, speed: Speed) {
  if (speed === "immediate") return { to: events.length, delay: 0 };
  const next = events[visible];
  const previous = events[visible - 1];
  if (!next) return { to: visible, delay: 0 };
  const time = Date.parse(next.timestamp);
  const family = (event: ExecutionEvent) => event.type.endsWith(".started") ? "start"
    : event.type === "checkpoint.saved" || event.type === "state.updated" ? "persistence" : event.type;
  let to = visible + 1;
  while (to < events.length && family(events[to]) === family(next)
    && Date.parse(events[to].timestamp) - time <= 12) to++;
  const gap = previous ? time - Date.parse(previous.timestamp) : 0;
  return { to, delay: previous ? Math.min(650, Math.max(175, gap)) * speeds[speed] : 0 };
}

export function decodeEvent(runId: string, lastId: string, data: string): ExecutionEvent {
  const event: ExecutionEvent = JSON.parse(data);
  if (!Number.isSafeInteger(event.sequence) || event.sequence < 1 || String(event.sequence) !== lastId
    || event.run_id !== runId || !Number.isFinite(Date.parse(event.timestamp))) {
    throw new Error("Invalid event cursor");
  }
  return event;
}

export function terminal(event: ExecutionEvent) {
  return event.component === "fastapi" && event.type.startsWith("workflow.")
    && (event.status === "completed" || event.status === "failed" || event.status === "cancelled" || event.status === "limit_reached");
}
