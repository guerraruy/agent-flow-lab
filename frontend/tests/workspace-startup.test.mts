import { strict as assert } from "node:assert";
import { setImmediate } from "node:timers/promises";
import { test, type TestContext } from "node:test";

import { ApiError, loadWorkspace } from "../src/features/workspace/api.ts";

const origin = "https://example.test";
process.env.NEXT_PUBLIC_API_URL = origin;
const scenario = { id: "customer_support", presets: [{ id: "shipped_order" }] } as const;
const history = "/runs?workflow_id=customer_support";

function prepare(t: TestContext, responses: (Response | Error)[]) {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const requests: string[] = [];
  t.mock.method(globalThis, "fetch", async (url: string, options: RequestInit) => {
    requests.push(`${options.method ?? "GET"} ${url.slice(origin.length)}`);
    assert.equal(options.credentials, "include");
    const response = responses.shift();
    assert.ok(response, "Unexpected startup request");
    if (response instanceof Error) throw response;
    return response;
  });
  return requests;
}

function load(signal = new AbortController().signal) {
  return loadWorkspace("customer_support", "en", signal);
}

async function advance(t: TestContext, delay: number) {
  await setImmediate();
  t.mock.timers.tick(delay);
  await setImmediate();
}

test("an available backend loads the catalogue, session and history immediately", async (t) => {
  const requests = prepare(t, [Response.json([scenario]), new Response(null, { status: 204 }), Response.json([])]);
  assert.deepEqual(await load(), { scenario, ownRuns: [] });
  assert.deepEqual(requests, ["GET /workflows", "POST /session", `GET ${history}`]);
});

test("startup retries delayed backend availability with backoff", async (t) => {
  const requests = prepare(t, [new TypeError("Failed to fetch"), new Response(null, { status: 502 }),
    Response.json([scenario]), new Response(null, { status: 204 }), Response.json([])]);
  const workspace = load();
  await advance(t, 1000);
  assert.deepEqual(requests, ["GET /workflows", "GET /workflows"]);
  await advance(t, 2000);
  assert.equal((await workspace).scenario.id, scenario.id);
  assert.deepEqual(requests, ["GET /workflows", "GET /workflows", "GET /workflows", "POST /session", `GET ${history}`]);
});

test("a transient session 503 recovers, and retrying history does not repost the session", async (t) => {
  const requests = prepare(t, [Response.json([scenario]), Response.json({ code: "database_unavailable" }, { status: 503 }),
    new Response(null, { status: 204 }), new Response(null, { status: 503 }), Response.json([])]);
  const workspace = load();
  await advance(t, 1000);
  await advance(t, 1000);
  assert.deepEqual((await workspace).ownRuns, []);
  assert.deepEqual(requests, ["GET /workflows", "POST /session", "POST /session", `GET ${history}`, `GET ${history}`]);
});

test("the 90-second deadline aborts an in-flight startup request", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const fetch = t.mock.method(globalThis, "fetch", (_url: string, { signal }: RequestInit) => new Promise((_resolve, reject) => {
    assert.ok(signal);
    signal.addEventListener("abort", () => reject(signal.reason), { once: true });
  }));
  const outcome = assert.rejects(load(), { name: "TimeoutError" });
  await advance(t, 89_999);
  assert.equal(fetch.mock.callCount(), 1);
  await advance(t, 1);
  await outcome;
  assert.equal(fetch.mock.callCount(), 1);
});

test("unmount aborts a pending retry before it can establish a session", async (t) => {
  const requests = prepare(t, [new Response(null, { status: 503 })]);
  const controller = new AbortController();
  const outcome = assert.rejects(load(controller.signal), { name: "AbortError" });
  await advance(t, 0);
  controller.abort();
  await outcome;
  await advance(t, 90_000);
  assert.deepEqual(requests, ["GET /workflows"]);
});

test("startup does not retry a permanent rejection or an ambiguous session POST failure", async (t) => {
  const requests = prepare(t, [new Response(null, { status: 403 }), Response.json([scenario]), new TypeError("Connection lost")]);
  await assert.rejects(load(), (error) => error instanceof ApiError && error.status === 403);
  await assert.rejects(load(), { name: "TypeError" });
  assert.deepEqual(requests, ["GET /workflows", "GET /workflows", "POST /session"]);
});
