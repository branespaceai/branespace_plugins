import { applyTheme, themeDefaults } from "@brane-uikit";
import { applyAppearance, validateAppearance } from "../common/appearance";
import { recordTypes, viewTypeId } from "./config";
import { hasExactKeys, isObject, parseQueryResult, type RecordPage } from "./validation";

export const protocol = "branespace.sandbox_view.bridge.v1";
export type PresentationMethod = "domain_records.present_create"
  | "domain_records.present_update" | "domain_records.present_delete";
export type PresentationOutcome = "completed" | "cancelled" | "conflict"
  | "unavailable" | "outcome_unknown";
type Method = "domain_records.query" | PresentationMethod | "host.appearance.subscribe";
const errorCodes = ["invalid_request", "not_found", "not_current", "rate_limited",
  "deadline_exceeded", "unavailable", "internal_error"];
const presentationOutcomes = ["completed", "cancelled", "conflict", "unavailable", "outcome_unknown"];

export class BridgeError extends Error {
  constructor(message: string, readonly code?: string) { super(message); }
}

interface PendingRequest {
  method: Method;
  recordTypeId?: string;
  resolve: (value: unknown) => void;
  reject: (reason: Error) => void;
  timeout: number;
}
export interface WorkspaceBridge {
  isReady(): boolean;
  onReady(listener: () => void): () => void;
  onClosed(listener: (message: string) => void): () => void;
  query(recordTypeId: string, cursor: string | null): Promise<RecordPage>;
  present(method: PresentationMethod, recordTypeId: string, recordId?: string): Promise<{
    outcome: PresentationOutcome;
  }>;
  dispose(): void;
}

/** Register synchronously: the fixed iframe host initializes immediately after executing the bundle. */
export function createWorkspaceBridge(): WorkspaceBridge {
  let port: MessagePort | null = null;
  let nonce: string | null = null;
  let closed = false;
  let subscribed = false;
  let requestNumber = 0;
  const pending = new Map<string, PendingRequest>();
  const readyListeners = new Set<() => void>();
  const closedListeners = new Set<(message: string) => void>();

  function close(message: string) {
    if (closed) return;
    closed = true;
    port?.close();
    port = null;
    window.removeEventListener("message", initialize);
    for (const active of pending.values()) {
      window.clearTimeout(active.timeout);
      active.reject(new BridgeError(active.method.startsWith("domain_records.present_")
        ? "The connection closed. The operation may have completed; check its state in Branespace."
        : "The Branespace connection closed."));
    }
    pending.clear();
    for (const listener of closedListeners) listener(message);
  }

  function invalid(active: PendingRequest | undefined, message: string) {
    active?.reject(new BridgeError(message));
    close(message);
  }

  function onMessage(event: MessageEvent<unknown>) {
    const value = event.data;
    if (!isObject(value) || value.protocol !== protocol || value.mount_nonce !== nonce) {
      close("The host message did not match this view.");
      return;
    }
    if (value.kind === "host_appearance_changed") {
      try {
        if (!subscribed || !hasExactKeys(value, ["protocol", "kind", "mount_nonce", "appearance"])) {
          throw new Error("Unexpected appearance message.");
        }
        applyAppearance(validateAppearance(value.appearance));
      } catch { close("The host returned invalid appearance settings."); }
      return;
    }
    if (typeof value.request_id !== "string" || !value.request_id.length || value.request_id.length > 128) {
      close("The host message did not match a request.");
      return;
    }
    const active = pending.get(value.request_id);
    if (!active) { close("The host returned an unknown request."); return; }
    window.clearTimeout(active.timeout);
    pending.delete(value.request_id);
    if (value.kind === "error") {
      if (!hasExactKeys(value, ["protocol", "kind", "mount_nonce", "request_id", "code", "message"])
        || typeof value.code !== "string" || !errorCodes.includes(value.code)
        || typeof value.message !== "string" || !value.message.length || value.message.length > 1024) {
        invalid(active, "The host returned an invalid error.");
      } else active.reject(new BridgeError(value.message, value.code));
      return;
    }
    if (value.kind !== "response" || value.method !== active.method || typeof value.outcome !== "string") {
      invalid(active, "The host returned an invalid response.");
      return;
    }
    if (active.method === "domain_records.query" || active.method === "host.appearance.subscribe") {
      if (value.outcome !== "completed" || !hasExactKeys(value, [
        "protocol", "kind", "mount_nonce", "request_id", "method", "outcome", "result",
      ])) { invalid(active, "The host returned an invalid read response."); return; }
      try {
        if (active.method === "host.appearance.subscribe") {
          const appearance = validateAppearance(value.result);
          subscribed = true;
          applyAppearance(appearance);
          active.resolve(appearance);
        } else active.resolve(parseQueryResult(value.result, active.recordTypeId!));
      } catch { invalid(active, "The host returned invalid view data."); }
      return;
    }
    if (!hasExactKeys(value, ["protocol", "kind", "mount_nonce", "request_id", "method", "outcome"])
      || !presentationOutcomes.includes(value.outcome)) {
      invalid(active, "The host returned an invalid presentation response.");
      return;
    }
    active.resolve({ outcome: value.outcome });
  }

  function request(method: Method, fields: Record<string, unknown>, recordTypeId?: string): Promise<unknown> {
    if (!port || !nonce || closed) return Promise.reject(new BridgeError("The Branespace connection is unavailable."));
    if (recordTypeId && !recordTypes.some((type) => type.id === recordTypeId)) {
      return Promise.reject(new BridgeError("This record type is unavailable."));
    }
    if (pending.size >= 16) return Promise.reject(new BridgeError("Too many requests are already in progress."));
    const requestId = `workspace-request-${++requestNumber}`;
    const envelope = { protocol, kind: "request", mount_nonce: nonce, request_id: requestId,
      method, ...(recordTypeId ? { record_type_id: recordTypeId } : {}), ...fields };
    return new Promise((resolve, reject) => {
      // Let the host's 30-second read / 30-minute presentation deadline win.
      const isPresentation = method.startsWith("domain_records.present_");
      const timeout = window.setTimeout(() => {
        pending.delete(requestId);
        reject(new BridgeError(isPresentation
          ? "The operation timed out. It may have completed; check its state in Branespace before trying again."
          : "The request timed out."));
      }, isPresentation ? 31 * 60 * 1000 : 31000);
      pending.set(requestId, { method, recordTypeId, resolve, reject, timeout });
      try { port!.postMessage(envelope); }
      catch {
        window.clearTimeout(timeout);
        pending.delete(requestId);
        reject(new BridgeError("The request could not be sent."));
      }
    });
  }

  function initialize(event: MessageEvent<unknown>) {
    const value = event.data;
    if (port || closed || event.source !== window.parent || event.ports.length !== 1
      || !isObject(value) || !hasExactKeys(value, ["protocol", "kind", "mount_nonce", "view_type_id"])
      || value.protocol !== protocol || value.kind !== "initialize" || value.view_type_id !== viewTypeId
      || typeof value.mount_nonce !== "string" || !value.mount_nonce.length || value.mount_nonce.length > 256) return;
    nonce = value.mount_nonce;
    port = event.ports[0];
    port.onmessage = onMessage;
    port.onmessageerror = () => close("The host could not decode a message.");
    port.start();
    port.postMessage({ protocol, kind: "ready", mount_nonce: nonce });
    window.removeEventListener("message", initialize);
    void request("host.appearance.subscribe", {}).catch((error: unknown) => {
      if (error instanceof BridgeError && error.code === "invalid_request") {
        applyTheme(document.documentElement, { ...themeDefaults,
          skin: window.matchMedia?.("(prefers-color-scheme: light)").matches ? "pearl" : "lunar" });
      }
    });
    for (const listener of readyListeners) listener();
  }

  window.addEventListener("message", initialize);
  return {
    isReady: () => port !== null && !closed,
    onReady(listener) { readyListeners.add(listener); return () => readyListeners.delete(listener); },
    onClosed(listener) { closedListeners.add(listener); return () => closedListeners.delete(listener); },
    query: (recordTypeId, cursor) => request("domain_records.query", {
      limit: 50, ...(cursor ? { cursor } : {}),
    }, recordTypeId) as Promise<RecordPage>,
    present: (method, recordTypeId, recordId) => request(method,
      recordId ? { record_id: recordId } : {}, recordTypeId) as Promise<{ outcome: PresentationOutcome }>,
    dispose() { close("This view was closed."); readyListeners.clear(); closedListeners.clear(); },
  };
}
