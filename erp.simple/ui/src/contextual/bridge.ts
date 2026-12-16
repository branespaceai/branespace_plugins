import { applyAppearance, validateAppearance } from "../common/appearance";
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
export type Document = { [key: string]: Json };
export interface BridgeReply { outcome: string; result?: unknown }
export interface ContextBridge { ready(): boolean; request(method: string, fields?: Record<string, unknown>): Promise<BridgeReply>; subscribe(callback: () => void): () => void; dispose(): void }
export const protocol = "branespace.sandbox_view.bridge.v3";
export function object(value: unknown): value is Record<string, unknown> { return value !== null && typeof value === "object" && !Array.isArray(value); }
function keys(value: object, expected: string[]): boolean { return Object.keys(value).sort().join() === [...expected].sort().join(); }
export function createContextBridge(viewTypeId: string, protocol = "branespace.sandbox_view.bridge.v3"): ContextBridge {
  let port: MessagePort | undefined;
  let nonce = "";
  let sequence = 0;
  let subscribed = false;
  const listeners = new Set<() => void>();
  const pending = new Map<string, { method: string; resolve: (value: BridgeReply) => void; reject: (error: Error) => void; timer: number }>();
  const notify = () => listeners.forEach(listener => listener());
  function close() { port?.close(); port = undefined; for (const item of pending.values()) { clearTimeout(item.timer); item.reject(new Error("The host bridge closed.")); } pending.clear(); notify(); }
  function request(method: string, fields: Record<string, unknown> = {}): Promise<BridgeReply> {
    if (!port || pending.size >= 16) return Promise.reject(new Error("The host bridge is unavailable."));
    const id = `context-request-${++sequence}`;
    return new Promise((resolve, reject) => {
      const timer = window.setTimeout(() => { pending.delete(id); reject(new Error("The host request timed out.")); }, method === "domain_records.propose_update" ? 31 * 60_000 : 31_000);
      pending.set(id, { method, resolve, reject, timer });
      port!.postMessage({ protocol, kind: "request", mount_nonce: nonce, request_id: id, method, ...fields });
    });
  }
  function message(event: MessageEvent) {
    const value: unknown = event.data;
    if (!object(value) || value.protocol !== protocol || value.mount_nonce !== nonce) return close();
    if (value.kind === "host_appearance_changed") {
      try {
        if (!subscribed || !keys(value, ["protocol", "kind", "mount_nonce", "appearance"])) throw new Error();
        applyAppearance(validateAppearance(value.appearance));
      } catch { close(); }
      return;
    }
    if (typeof value.request_id !== "string") return close();
    const active = pending.get(value.request_id);
    if (!active) return close();
    clearTimeout(active.timer); pending.delete(value.request_id);
    if (value.kind === "error") {
      if (!keys(value, ["protocol", "kind", "mount_nonce", "request_id", "code", "message"]) ||
          typeof value.message !== "string" || value.message.length > 1024 || typeof value.code !== "string") {
        active.reject(new Error("Invalid bridge error.")); close(); return;
      }
      active.reject(new Error(value.message)); return;
    }
    const reads = active.method !== "domain_records.propose_update";
    if (!keys(value, ["protocol", "kind", "mount_nonce", "request_id", "method", "outcome", ...(reads ? ["result"] : [])]) ||
        value.kind !== "response" || value.method !== active.method || typeof value.outcome !== "string" ||
        (reads ? value.outcome !== "completed" : !["completed", "cancelled", "conflict", "unavailable", "outcome_unknown"].includes(value.outcome))) {
      active.reject(new Error("Invalid bridge response.")); close(); return;
    }
    active.resolve(value as unknown as BridgeReply);
  }
  function initialize(event: MessageEvent) {
    const value: unknown = event.data;
    if (port || event.source !== window.parent || event.ports.length !== 1 || !object(value) ||
        !keys(value, ["protocol", "kind", "mount_nonce", "view_type_id"]) || value.protocol !== protocol ||
        value.kind !== "initialize" || value.view_type_id !== viewTypeId || typeof value.mount_nonce !== "string" ||
        !value.mount_nonce || value.mount_nonce.length > 256) return;
    nonce = value.mount_nonce; port = event.ports[0]; port.onmessage = message; port.onmessageerror = close; port.start();
    port.postMessage({ protocol, kind: "ready", mount_nonce: nonce });
    window.removeEventListener("message", initialize);
    void request("host.appearance.subscribe").then(reply => { applyAppearance(validateAppearance(reply.result)); subscribed = true; }).catch(() => {});
    notify();
  }
  window.addEventListener("message", initialize);
  return { ready: () => port !== undefined, request, subscribe(callback) { listeners.add(callback); return () => listeners.delete(callback); },
    dispose() { window.removeEventListener("message", initialize); close(); listeners.clear(); } };
}
