import { strict as assert } from "node:assert";
import { test } from "node:test";

import { decodeEvent, emptyStore, eventReducer, presentationStep } from "../src/features/workspace/events.ts";
import type { ExecutionEvent } from "../src/lib/execution-event";

function event(sequence: number, type: ExecutionEvent["type"], ms: number, run_id = "run"): ExecutionEvent {
  return {
    sequence, type, run_id, timestamp: new Date(ms).toISOString(),
    mode: "simulation", component: "langgraph", node_id: null, operation_id: null,
    parent_operation_id: null, duration_ms: null, data: {}, status: null,
  };
}

test("reconnect keeps the first copy and resumes at the next contiguous cursor", () => {
  const first = event(1, "workflow.started", 0);
  const second = event(2, "node.started", 5);
  const third = event(3, "node.completed", 10);
  const receive = (state: typeof emptyStore, event: ExecutionEvent) => eventReducer(state, { type: "receive", event });
  const state = receive(emptyStore, decodeEvent("run", "1", JSON.stringify(first)));
  assert.equal(receive(state, first), state);
  assert.equal(receive(state, third), state);
  assert.equal(receive(state, { ...second, run_id: "another" }), state);
  assert.throws(() => decodeEvent("run", "3", JSON.stringify(second)));
  assert.deepEqual(receive(receive(state, second), third).events, [first, second, third]);
});

test("paced playback groups nearby starts and preserves actual times and order", () => {
  const events = [event(1, "node.started", 10), event(2, "node.started", 12), event(3, "node.completed", 16)];
  assert.deepEqual(presentationStep(events, 0, "normal"), { to: 2, delay: 0 });
  assert.deepEqual(presentationStep(events, 2, "normal"), { to: 3, delay: 175 });
  assert.deepEqual(presentationStep(events, 0, "immediate"), { to: 3, delay: 0 });
  assert.deepEqual(events.map((value) => Date.parse(value.timestamp)), [10, 12, 16]);
});

test("reopening a run shows recorded history immediately and paces later events", () => {
  const historical = event(1, "node.completed", 10);
  const next = event(2, "node.started", 20);
  const reopened = eventReducer(emptyStore, { type: "receive", event: historical, historical: true });
  const resumed = eventReducer(reopened, { type: "receive", event: next });
  assert.equal(reopened.visible, 1);
  assert.equal(resumed.visible, 1);
  assert.deepEqual(resumed.events, [historical, next]);
});
