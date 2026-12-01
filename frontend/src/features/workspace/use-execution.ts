"use client";

import { useEffect, useReducer, useState, useSyncExternalStore, type Dispatch, type SetStateAction } from "react";

import { api, ApiError, apiUrl, type Run } from "./api";
import { decodeEvent, emptyStore, eventReducer, presentationStep, terminal, type Speed } from "./events";

export type StreamState = "syncing" | "receiving" | "reconnecting" | "closed" | "unavailable";
const reducedQuery = "(prefers-reduced-motion: reduce)";
function subscribe(callback: () => void) {
  const media = window.matchMedia(reducedQuery);
  media.addEventListener("change", callback);
  return () => media.removeEventListener("change", callback);
}

export function useExecution(runId: string | undefined, setRun: Dispatch<SetStateAction<Run | null>>, speed: Speed) {
  const [store, dispatch] = useReducer(eventReducer, emptyStore);
  const [connectionState, setConnectionState] = useState<{ runId: string; state: StreamState }>();
  const reduced = useSyncExternalStore(subscribe, () => window.matchMedia(reducedQuery).matches, () => false);
  const { events, visible } = store;

  useEffect(() => {
    dispatch({ type: "reset" });
    if (!runId) return;
    const id = runId;
    const controller = new AbortController();
    const setStream = (state: StreamState) => {
      if (!controller.signal.aborted) setConnectionState({ runId: id, state });
    };
    let source: EventSource | undefined;
    let timer: ReturnType<typeof setTimeout>;
    let cursor = 0;
    let failures = 0;
    let ended = false;

    async function refresh() {
      const current = await api<Run>(`/runs/${runId}`, "en", { signal: controller.signal });
      // A late snapshot must not replace a later cancellation or terminal status.
      setRun((previous) => {
        if (previous?.id !== current.id || previous.finished_at
          || (previous.cancel_requested && !current.cancel_requested)
          || (previous.status === "running" && current.status === "created")) return previous;
        return current;
      });
    }

    function retry(action: () => void) {
      if (controller.signal.aborted) return;
      clearTimeout(timer);
      setStream("reconnecting");
      timer = setTimeout(action, Math.min(6000, 750 * 2 ** Math.min(failures++, 3)));
    }

    function refreshAfterClose() {
      void refresh().then(() => {
        if (!controller.signal.aborted) setStream("closed");
      }).catch((error) => handleRefreshError(error, refreshAfterClose));
    }

    function handleRefreshError(error: unknown, action: () => void) {
      if (controller.signal.aborted) return;
      if (error instanceof ApiError && [401, 403, 404].includes(error.status)) {
        source?.close();
        setStream("unavailable");
      } else {
        retry(action);
      }
    }

    function connect() {
      if (controller.signal.aborted) return;
      const connection = new EventSource(apiUrl(`/runs/${runId}/events?after=${cursor}`), { withCredentials: true });
      source = connection;
      connection.onopen = () => {
        setStream("receiving");
        void refresh().catch(() => {
          // A disconnect or the terminal observation will trigger a fresh snapshot.
        });
      };
      connection.onmessage = ({ data, lastEventId }) => {
        try {
          const event = decodeEvent(id, lastEventId, data);
          if (event.sequence <= cursor) return;
          if (event.sequence !== cursor + 1) throw new Error("Missing execution event");
          cursor = event.sequence;
          failures = 0;
          dispatch({ type: "receive", event });
          if (terminal(event)) {
            ended = true;
            connection.close();
            refreshAfterClose();
          }
        } catch {
          disconnect();
        }
      };
      function disconnect() {
        connection.close();
        if (ended || controller.signal.aborted) return;
        // EventSource does not expose HTTP status codes. Check ownership via REST.
        retry(reconnect);
      }
      connection.onerror = disconnect;
    }

    function reconnect() {
      void refresh().then(connect).catch((error) => handleRefreshError(error, reconnect));
    }

    connect();
    return () => {
      controller.abort();
      source?.close();
      clearTimeout(timer);
    };
  }, [runId, setRun]);

  useEffect(() => {
    if (visible >= events.length) return;
    const step = presentationStep(events, visible, reduced ? "immediate" : speed);
    if (!step.delay) {
      dispatch({ type: "advance", to: step.to });
      return;
    }
    const timer = setTimeout(() => dispatch({ type: "advance", to: step.to }), step.delay);
    return () => clearTimeout(timer);
  }, [events, visible, reduced, speed]);

  const stream = !runId ? "closed" : connectionState?.runId === runId ? connectionState.state : "syncing";
  return { events: events.slice(0, visible), behind: visible < events.length, stream, reduced };
}
