import { afterEach, describe, expect, it, vi } from "vitest";
import { mediaPlayerViewTypeId, mediaType, pluginId, projectCardViewTypeId, projectType } from "../../src/app/config";
import { createContextBridge, protocol, type ContextBridge } from "../../src/contextual/bridge";
import { parseContextRead } from "../../src/contextual/context";

const DIGEST = `sha256:${"d".repeat(64)}`;
const NONCE = "mount-3";
const RECORD_ID = "2f7b1c6e-4d0b-4f08-9d76-3a1b1a2c3d4e";
const cleanups: (() => void)[] = [];
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); });

class TestPort {
  onmessage: ((event: MessageEvent<unknown>) => void) | null = null;
  onmessageerror: (() => void) | null = null;
  postMessage = vi.fn();
  start = vi.fn();
  close = vi.fn();
  receive(value: unknown) { this.onmessage?.({ data: value } as MessageEvent<unknown>); }
  sent(index: number): Record<string, unknown> { return this.postMessage.mock.calls[index]![0] as Record<string, unknown>; }
}
export function contextFixture(recordTypeId = mediaType.id, document: Record<string, unknown> = { name: "take3.mp4", kind: "video" }, revision = 2, extra: Record<string, unknown> = {}) {
  return { schema_version: 1,
    subject: { kind: "domain_record", declaring_plugin_id: pluginId, record_type_id: recordTypeId, declaration_digest: DIGEST, record_id: RECORD_ID, observed_revision: 1 },
    record: { schema_version: 1, corpus_revision: 9, document, record: { record_id: RECORD_ID, revision, lifecycle_state: "active", label: String(document.name), summary: "video",
      created_event_sequence: 1, created_at: "2026-10-17T08:00:00Z", changed_event_sequence: revision, changed_at: "2026-10-17T09:00:00Z",
      declaring_plugin_id: pluginId, record_type_id: recordTypeId, declaration_digest: DIGEST } },
    host: { theme: "dark", display_mode: "inline" }, ...extra };
}
function initializeBridge(viewTypeId = mediaPlayerViewTypeId, recordTypeId = mediaType.id): { bridge: ContextBridge; port: TestPort } {
  const bridge = createContextBridge(viewTypeId, recordTypeId);
  cleanups.push(() => bridge.dispose());
  const port = new TestPort();
  window.dispatchEvent(new MessageEvent("message", { source: window.parent, ports: [port as unknown as MessagePort],
    data: { protocol, kind: "initialize", mount_nonce: NONCE, view_type_id: viewTypeId } }));
  return { bridge, port };
}
function response(request: Record<string, unknown>, result?: unknown, outcome = "completed") {
  return { protocol, kind: "response", mount_nonce: NONCE, request_id: request.request_id, method: request.method, outcome, ...(result === undefined ? {} : { result }) };
}
const appearance = { schema_version: 1, skin: "eclipse", density: "compact", motion: "reduced", glass: false, roundness: 100 };

describe("contextual bridge", () => {
  it("answers ready on the v3 protocol, subscribes to appearance and counts requests", () => {
    const { bridge, port } = initializeBridge();
    expect(bridge.isReady()).toBe(true);
    expect(port.sent(0)).toEqual({ protocol, kind: "ready", mount_nonce: NONCE });
    expect(port.sent(1)).toEqual({ protocol, kind: "request", mount_nonce: NONCE, request_id: "context-request-1", method: "host.appearance.subscribe" });
    port.receive(response(port.sent(1), appearance));
    expect(document.documentElement.dataset.skin).toBe("eclipse");
    expect(bridge.requestsUsed()).toBe(1);
  });
  it("reads the bound context exactly and reports every proposal outcome", async () => {
    const { bridge, port } = initializeBridge();
    const read = bridge.readContext();
    expect(port.sent(2)).toEqual({ protocol, kind: "request", mount_nonce: NONCE, request_id: "context-request-2", method: "context.read" });
    port.receive(response(port.sent(2), contextFixture()));
    const context = await read;
    expect(context.record.revision).toBe(2);
    expect(context.subject.observed_revision).toBe(1);
    expect(context.document).toEqual({ name: "take3.mp4", kind: "video" });
    expect(context.host).toEqual({ theme: "dark", display_mode: "inline" });
    for (const outcome of ["completed", "cancelled", "conflict", "unavailable", "outcome_unknown"]) {
      const proposal = bridge.proposeUpdate(2, { name: "take3.mp4", kind: "video", marks: [] });
      const request = port.sent(port.postMessage.mock.calls.length - 1);
      expect(request).toEqual({ protocol, kind: "request", mount_nonce: NONCE, request_id: request.request_id, method: "domain_records.propose_update",
        expected_revision: 2, document: { name: "take3.mp4", kind: "video", marks: [] } });
      port.receive(response(request, undefined, outcome));
      expect(await proposal).toEqual({ outcome });
    }
  });
  it("closes the view when a proposal reply smuggles a result or an unlisted outcome", async () => {
    for (const reply of [{ result: { applied: true } }, { outcome: "applied" }, { outcome: ["completed"] }]) {
      const { bridge, port } = initializeBridge();
      const closed = vi.fn();
      bridge.onClosed(closed);
      const proposal = bridge.proposeUpdate(2, { name: "x", kind: "video" });
      port.receive({ ...response(port.sent(2)), ...reply });
      await expect(proposal).rejects.toThrow(/invalid (proposal )?response/);
      expect(closed).toHaveBeenCalledTimes(1);
      expect(bridge.isReady()).toBe(false);
      bridge.dispose();
    }
  });
  it("rejects a context for another record type, plugin or subject and closes", async () => {
    const { bridge, port } = initializeBridge(projectCardViewTypeId, projectType.id);
    const read = bridge.readContext();
    port.receive(response(port.sent(2), contextFixture(mediaType.id)));
    await expect(read).rejects.toThrow();
    expect(bridge.isReady()).toBe(false);
  });
  it("surfaces host errors without closing and keeps a pending proposal uncertain on close", async () => {
    const { bridge, port } = initializeBridge();
    const read = bridge.readContext();
    port.receive({ protocol, kind: "error", mount_nonce: NONCE, request_id: port.sent(2).request_id, code: "not_current", message: "The context is no longer current." });
    await expect(read).rejects.toThrow("no longer current");
    expect(bridge.isReady()).toBe(true);
    const proposal = bridge.proposeUpdate(2, { name: "x", kind: "video" });
    port.receive({ protocol, kind: "host_appearance_changed", mount_nonce: "other", appearance });
    await expect(proposal).rejects.toThrow("may have completed");
    expect(bridge.isReady()).toBe(false);
  });
});

describe("context.read validation", () => {
  it("accepts the host shape with an optional authority id and refuses drift", () => {
    const parsed = parseContextRead(contextFixture(mediaType.id, { name: "a.mp4", kind: "video" }, 3, { subject: { ...contextFixture().subject, authority_id: "ai.branespace.core/local" } }), mediaType.id);
    expect(parsed.subject.authority_id).toBe("ai.branespace.core/local");
    expect(parsed.record.declaration_digest).toBe(DIGEST);
    const base = contextFixture();
    expect(() => parseContextRead({ ...base, extra: 1 }, mediaType.id)).toThrow();
    expect(() => parseContextRead({ ...base, subject: { ...base.subject, declaring_plugin_id: "ai.other" } }, mediaType.id)).toThrow();
    expect(() => parseContextRead({ ...base, subject: { ...base.subject, record_id: "another" } }, mediaType.id)).toThrow("does not match");
    expect(() => parseContextRead({ ...base, subject: { ...base.subject, observed_revision: 1.5 } }, mediaType.id)).toThrow();
    expect(() => parseContextRead({ ...base, record: { ...base.record, document: null } }, mediaType.id)).toThrow("no document");
    expect(() => parseContextRead({ ...base, host: { theme: "sepia", display_mode: "inline" } }, mediaType.id)).toThrow("display facts");
    expect(() => parseContextRead({ ...base, record: { ...base.record, record: { ...base.record.record, declaration_digest: `sha256:${"e".repeat(64)}` } } }, mediaType.id)).toThrow("bound subject");
  });
});
