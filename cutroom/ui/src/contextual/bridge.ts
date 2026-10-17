import { requestBudget } from "../app/config";
import { applyAppearance, applyDefaultAppearance, validateAppearance } from "../bridge/appearance";
import { hasExactKeys, isObject, type Document } from "../bridge/validation";
import { parseContextRead, type ContextRead } from "./context";

/** The v3 contextual bridge: one bound record, `context.read` and a reviewed `propose_update`. */
export const protocol = "branespace.sandbox_view.bridge.v3";
export type ProposalOutcome = "completed" | "cancelled" | "conflict" | "unavailable" | "outcome_unknown";
type Method = "host.appearance.subscribe" | "context.read" | "domain_records.propose_update";
const errorCodes = ["invalid_request", "not_found", "not_current", "rate_limited", "deadline_exceeded", "unavailable", "internal_error"];
const proposalOutcomes: readonly string[] = ["completed", "cancelled", "conflict", "unavailable", "outcome_unknown"];
const READ_TIMEOUT_MS = 31_000;
const PROPOSAL_TIMEOUT_MS = 31 * 60 * 1000;

export class BridgeError extends Error {
  constructor(message: string, readonly code?: string) { super(message); }
}
interface PendingRequest { method: Method; resolve: (value: unknown) => void; reject: (reason: Error) => void; timeout: number }
export interface ContextBridge {
  isReady(): boolean;
  onReady(listener: () => void): () => void;
  onClosed(listener: (message: string) => void): () => void;
  /** Requests sent so far in this mount; the host closes the view at the budget. */
  requestsUsed(): number;
  readContext(): Promise<ContextRead>;
  /** Hands a complete replacement document to the host's review; the host owns approval and the write. */
  proposeUpdate(expectedRevision: number, document: Document): Promise<{ outcome: ProposalOutcome }>;
  dispose(): void;
}

/** Register synchronously: the fixed frame host initializes right after evaluating the bundle. */
export function createContextBridge(viewTypeId: string, recordTypeId: string): ContextBridge {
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
      active.reject(new BridgeError(active.method === "domain_records.propose_update"
        ? "The connection closed. The save may have completed; check the record in Branespace."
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
    if (!isObject(value) || value.protocol !== protocol || value.mount_nonce !== nonce) { close("The host message did not match this view."); return; }
    if (value.kind === "host_appearance_changed") {
      try {
        if (!subscribed || !hasExactKeys(value, ["protocol", "kind", "mount_nonce", "appearance"])) throw new Error("Unexpected appearance message.");
        applyAppearance(validateAppearance(value.appearance));
      } catch { close("The host returned invalid appearance settings."); }
      return;
    }
    if (typeof value.request_id !== "string" || !value.request_id.length || value.request_id.length > 128) { close("The host message did not match a request."); return; }
    const active = pending.get(value.request_id);
    if (!active) { close("The host returned an unknown request."); return; }
    window.clearTimeout(active.timeout);
    pending.delete(value.request_id);
    if (value.kind === "error") {
      if (!hasExactKeys(value, ["protocol", "kind", "mount_nonce", "request_id", "code", "message"]) || typeof value.code !== "string"
        || !errorCodes.includes(value.code) || typeof value.message !== "string" || !value.message.length || value.message.length > 1024) {
        invalid(active, "The host returned an invalid error.");
      } else active.reject(new BridgeError(value.message, value.code));
      return;
    }
    if (value.kind !== "response" || value.method !== active.method || typeof value.outcome !== "string") { invalid(active, "The host returned an invalid response."); return; }
    if (active.method === "domain_records.propose_update") {
      if (!hasExactKeys(value, ["protocol", "kind", "mount_nonce", "request_id", "method", "outcome"]) || !proposalOutcomes.includes(value.outcome)) {
        invalid(active, "The host returned an invalid proposal response."); return;
      }
      active.resolve({ outcome: value.outcome });
      return;
    }
    if (value.outcome !== "completed" || !hasExactKeys(value, ["protocol", "kind", "mount_nonce", "request_id", "method", "outcome", "result"])) {
      invalid(active, "The host returned an invalid read response."); return;
    }
    try {
      if (active.method === "host.appearance.subscribe") {
        const appearance = validateAppearance(value.result);
        subscribed = true;
        applyAppearance(appearance);
        active.resolve(appearance);
      } else active.resolve(parseContextRead(value.result, recordTypeId));
    } catch (error) { invalid(active, error instanceof Error ? error.message : "The host returned invalid view data."); }
  }
  function request(method: Method, fields: Record<string, unknown>): Promise<unknown> {
    if (!port || !nonce || closed) return Promise.reject(new BridgeError("The Branespace connection is unavailable."));
    if (pending.size >= 16) return Promise.reject(new BridgeError("Too many requests are already in progress."));
    if (requestNumber >= requestBudget) return Promise.reject(new BridgeError("This view has used its request budget; reopen it to continue."));
    const requestId = `context-request-${++requestNumber}`;
    const envelope = { protocol, kind: "request", mount_nonce: nonce, request_id: requestId, method, ...fields };
    return new Promise((resolve, reject) => {
      const isProposal = method === "domain_records.propose_update";
      const timeout = window.setTimeout(() => {
        pending.delete(requestId);
        reject(new BridgeError(isProposal
          ? "The save timed out. It may have completed; check the record in Branespace before trying again."
          : "The request timed out."));
      }, isProposal ? PROPOSAL_TIMEOUT_MS : READ_TIMEOUT_MS);
      pending.set(requestId, { method, resolve, reject, timeout });
      try { port!.postMessage(envelope); }
      catch { window.clearTimeout(timeout); pending.delete(requestId); reject(new BridgeError("The request could not be sent.")); }
    });
  }
  function initialize(event: MessageEvent<unknown>) {
    const value = event.data;
    if (port || closed || event.source !== window.parent || event.ports.length !== 1 || !isObject(value)
      || !hasExactKeys(value, ["protocol", "kind", "mount_nonce", "view_type_id"]) || value.protocol !== protocol
      || value.kind !== "initialize" || value.view_type_id !== viewTypeId || typeof value.mount_nonce !== "string"
      || !value.mount_nonce.length || value.mount_nonce.length > 256) return;
    nonce = value.mount_nonce;
    port = event.ports[0]!;
    port.onmessage = onMessage;
    port.onmessageerror = () => close("The host could not decode a message.");
    port.start();
    port.postMessage({ protocol, kind: "ready", mount_nonce: nonce });
    window.removeEventListener("message", initialize);
    void request("host.appearance.subscribe", {}).catch((error: unknown) => {
      if (error instanceof BridgeError && error.code === "invalid_request") applyDefaultAppearance();
    });
    for (const listener of readyListeners) listener();
  }
  window.addEventListener("message", initialize);
  return {
    isReady: () => port !== null && !closed,
    onReady(listener) { readyListeners.add(listener); return () => readyListeners.delete(listener); },
    onClosed(listener) { closedListeners.add(listener); return () => closedListeners.delete(listener); },
    requestsUsed: () => requestNumber,
    readContext: () => request("context.read", {}) as Promise<ContextRead>,
    proposeUpdate: (expectedRevision, document) => request("domain_records.propose_update", { expected_revision: expectedRevision, document }) as Promise<{ outcome: ProposalOutcome }>,
    dispose() { close("This view was closed."); readyListeners.clear(); closedListeners.clear(); },
  };
}
