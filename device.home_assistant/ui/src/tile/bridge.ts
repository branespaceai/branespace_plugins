// Bridge v3 client for one contextual frame. Only context.read and the
// appearance subscription are used; the tile has no operation and no network.
import { applyAppearance, validateAppearance } from "./appearance";

export const protocol = "branespace.sandbox_view.bridge.v3";
export interface BridgeReply { outcome: string; result?: unknown }
export interface TileBridge {
  ready(): boolean;
  request(method: "context.read" | "host.appearance.subscribe"): Promise<BridgeReply>;
  subscribe(callback: () => void): () => void;
  dispose(): void;
}
export class BridgeError extends Error {
  constructor(readonly code: string) { super("The host could not answer this request."); }
}
export function object(value: unknown): value is Record<string, unknown> {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}
function keys(value: object, expected: string[]): boolean {
  return Object.keys(value).sort().join() === [...expected].sort().join();
}

export function createTileBridge(viewTypeId: string): TileBridge {
  let port: MessagePort | undefined;
  let nonce = "";
  let sequence = 0;
  let subscribed = false;
  const listeners = new Set<() => void>();
  const pending = new Map<string, { method: string; resolve: (value: BridgeReply) => void; reject: (error: Error) => void; timer: number }>();
  const notify = () => listeners.forEach(listener => listener());
  function close() {
    port?.close(); port = undefined;
    for (const item of pending.values()) { clearTimeout(item.timer); item.reject(new BridgeError("closed")); }
    pending.clear(); notify();
  }
  function request(method: string): Promise<BridgeReply> {
    if (!port || pending.size >= 4) return Promise.reject(new BridgeError("unavailable"));
    const id = `tile-request-${++sequence}`;
    return new Promise((resolve, reject) => {
      const timer = window.setTimeout(() => { pending.delete(id); reject(new BridgeError("deadline_exceeded")); }, 31_000);
      pending.set(id, { method, resolve, reject, timer });
      port!.postMessage({ protocol, kind: "request", mount_nonce: nonce, request_id: id, method });
    });
  }
  function message(event: MessageEvent) {
    const value: unknown = event.data;
    if (!object(value) || value.protocol !== protocol || value.mount_nonce !== nonce) return close();
    if (value.kind === "host_appearance_changed") {
      try {
        if (!subscribed || !keys(value, ["protocol", "kind", "mount_nonce", "appearance"])) throw new Error();
        applyAppearance(document.documentElement, validateAppearance(value.appearance));
      } catch { close(); }
      return;
    }
    if (typeof value.request_id !== "string") return close();
    const active = pending.get(value.request_id);
    if (!active) return close();
    clearTimeout(active.timer); pending.delete(value.request_id);
    if (value.kind === "error") {
      if (!keys(value, ["protocol", "kind", "mount_nonce", "request_id", "code", "message"]) ||
          typeof value.code !== "string" || value.code.length > 64 || typeof value.message !== "string") {
        active.reject(new BridgeError("invalid")); close(); return;
      }
      active.reject(new BridgeError(value.code)); return;
    }
    if (!keys(value, ["protocol", "kind", "mount_nonce", "request_id", "method", "outcome", "result"]) ||
        value.kind !== "response" || value.method !== active.method || value.outcome !== "completed") {
      active.reject(new BridgeError("invalid")); close(); return;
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
    void request("host.appearance.subscribe").then(reply => {
      applyAppearance(document.documentElement, validateAppearance(reply.result)); subscribed = true;
    }).catch(() => {});
    notify();
  }
  window.addEventListener("message", initialize);
  return {
    ready: () => port !== undefined,
    request: method => request(method),
    subscribe(callback) { listeners.add(callback); return () => listeners.delete(callback); },
    dispose() { window.removeEventListener("message", initialize); close(); listeners.clear(); },
  };
}
