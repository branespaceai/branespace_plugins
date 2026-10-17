import { afterEach, describe, expect, it, vi } from "vitest";
import { createStudioBridge, protocol, type StudioBridge } from "../src/bridge/client";
import { pluginId, projectType, viewTypeId } from "../src/app/config";

const DIGEST = `sha256:${"b".repeat(64)}`;
const NONCE = "mount-1";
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
function initializeBridge(): { bridge: StudioBridge; port: TestPort } {
  const bridge = createStudioBridge();
  cleanups.push(() => bridge.dispose());
  const port = new TestPort();
  window.dispatchEvent(new MessageEvent("message", {
    source: window.parent, ports: [port as unknown as MessagePort],
    data: { protocol, kind: "initialize", mount_nonce: NONCE, view_type_id: viewTypeId },
  }));
  return { bridge, port };
}
function response(request: Record<string, unknown>, result?: unknown) {
  return { protocol, kind: "response", mount_nonce: NONCE, request_id: request.request_id, method: request.method,
    outcome: "completed", ...(result === undefined ? {} : { result }) };
}
const appearance = { schema_version: 1, skin: "pearl", density: "comfortable", motion: "reduced", glass: false, roundness: 80 };

describe("studio bridge", () => {
  it("registers synchronously, answers ready and subscribes to appearance", () => {
    const { bridge, port } = initializeBridge();
    expect(bridge.isReady()).toBe(true);
    expect(port.sent(0)).toEqual({ protocol, kind: "ready", mount_nonce: NONCE });
    expect(port.sent(1)).toMatchObject({ kind: "request", method: "host.appearance.subscribe" });
    port.receive(response(port.sent(1), appearance));
    expect(document.documentElement.dataset.skin).toBe("pearl");
    expect(bridge.requestsUsed()).toBe(1);
  });

  it("resolves validated query and read results and reports presentation outcomes", async () => {
    const { bridge, port } = initializeBridge();
    const query = bridge.query(projectType.id, null);
    expect(port.sent(2)).toMatchObject({ method: "domain_records.query", record_type_id: projectType.id, limit: 50 });
    port.receive(response(port.sent(2), { schema_version: 1, declaring_plugin_id: pluginId, record_type_id: projectType.id,
      declaration_digest: DIGEST, corpus_revision: 3, records: [] }));
    expect((await query).records).toEqual([]);
    const recordId = "2f7b1c6e-4d0b-4f08-9d76-3a1b1a2c3d4e";
    const read = bridge.read(projectType.id, recordId);
    expect(port.sent(3)).toMatchObject({ method: "domain_records.read", record_type_id: projectType.id, record_id: recordId });
    port.receive(response(port.sent(3), { schema_version: 1, corpus_revision: 3, document: { name: "Trailer" }, record: {
      record_id: recordId, revision: 1, lifecycle_state: "active", label: "Trailer", summary: "", created_event_sequence: 1,
      created_at: "2026-10-16T12:00:00Z", changed_event_sequence: 1, changed_at: "2026-10-16T12:00:00Z",
      declaring_plugin_id: pluginId, record_type_id: projectType.id, declaration_digest: DIGEST } }));
    expect((await read).document).toEqual({ name: "Trailer" });
    const presentation = bridge.present("domain_records.present_update", projectType.id, recordId);
    expect(port.sent(4)).toMatchObject({ method: "domain_records.present_update", record_id: recordId });
    port.receive({ protocol, kind: "response", mount_nonce: NONCE, request_id: port.sent(4).request_id,
      method: "domain_records.present_update", outcome: "conflict" });
    expect(await presentation).toEqual({ outcome: "conflict" });
  });

  it("closes the view on an invalid host reply and rejects pending work", async () => {
    const { bridge, port } = initializeBridge();
    const closed = vi.fn();
    bridge.onClosed(closed);
    const read = bridge.read(projectType.id, "2f7b1c6e-4d0b-4f08-9d76-3a1b1a2c3d4e");
    port.receive(response(port.sent(2), { bogus: true }));
    await expect(read).rejects.toThrow();
    expect(closed).toHaveBeenCalledTimes(1);
    expect(bridge.isReady()).toBe(false);
    expect(port.close).toHaveBeenCalled();
    await expect(bridge.query(projectType.id, null)).rejects.toThrow();
  });

  it("ignores initialize messages for another view or without a port", () => {
    const bridge = createStudioBridge();
    cleanups.push(() => bridge.dispose());
    window.dispatchEvent(new MessageEvent("message", { source: window.parent, ports: [new TestPort() as unknown as MessagePort],
      data: { protocol, kind: "initialize", mount_nonce: NONCE, view_type_id: "other.view.v1" } }));
    window.dispatchEvent(new MessageEvent("message", { source: window.parent,
      data: { protocol, kind: "initialize", mount_nonce: NONCE, view_type_id: viewTypeId } }));
    expect(bridge.isReady()).toBe(false);
  });
});
