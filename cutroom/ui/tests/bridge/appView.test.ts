import { describe, expect, it, vi } from "vitest";
import { pluginId, projectType, viewTypeId } from "../../src/app/config";
import { createBraneViewBridge } from "../../src/bridge/appView";
import type { BraneView } from "../../src/types/braneView";

const DIGEST = `sha256:${"b".repeat(64)}`;
const RECORD_ID = "2f7b1c6e-4d0b-4f08-9d76-3a1b1a2c3d4e";
const appearance = { schema_version: 1, skin: "pearl", density: "comfortable", motion: "reduced", glass: false, roundness: 80 };
type Request = (method: string, parameters?: Readonly<Record<string, unknown>>) => Promise<unknown>;

/** The host's window.braneView as the fixed bootstrap builds it: ready resolves after the bundle ran. */
function fakeView(request: Request, viewType = viewTypeId) {
  let resolveReady: () => void = () => undefined;
  const ready = new Promise<void>((resolve) => { resolveReady = resolve; });
  const view = {
    ready, viewTypeId: viewType, fileAccess: ["export", "open", "save"], workerAccess: true,
    files: { open: vi.fn(), save: vi.fn(), export: vi.fn(), release: vi.fn() }, readAsset: vi.fn(), createWorker: vi.fn(),
    request: vi.fn(request),
    subscribeAppearance: vi.fn(async (listener: (value: Readonly<Record<string, unknown>>) => void) => { listener(appearance); return () => undefined; }),
    dispose: vi.fn(),
  };
  return { view: view as unknown as BraneView, calls: view.request, dispose: view.dispose, resolveReady: () => { resolveReady(); return ready; } };
}
const page = { schema_version: 1, declaring_plugin_id: pluginId, record_type_id: projectType.id, declaration_digest: DIGEST, corpus_revision: 3, records: [] };
const read = { schema_version: 1, corpus_revision: 3, document: { name: "Trailer" }, record: {
  record_id: RECORD_ID, revision: 1, lifecycle_state: "active", label: "Trailer", summary: "", created_event_sequence: 1,
  created_at: "2026-10-16T12:00:00Z", changed_event_sequence: 1, changed_at: "2026-10-16T12:00:00Z",
  declaring_plugin_id: pluginId, record_type_id: projectType.id, declaration_digest: DIGEST } };

describe("bridge over the v5 application host", () => {
  it("becomes ready with the host, applies the host appearance and counts only record requests", async () => {
    const { view, resolveReady } = fakeView(async () => undefined);
    const bridge = createBraneViewBridge(view);
    const onReady = vi.fn();
    bridge.onReady(onReady);
    expect(bridge.isReady()).toBe(false);
    await resolveReady();
    expect(bridge.isReady()).toBe(true);
    expect(onReady).toHaveBeenCalledTimes(1);
    expect(document.documentElement.dataset.skin).toBe("pearl");
    expect(bridge.requestsUsed()).toBe(0);
  });

  it("maps query, read and presentation results, including a completed presentation that carries no result", async () => {
    const { view, calls, resolveReady } = fakeView(async (method) => method === "domain_records.query" ? page : method === "domain_records.read" ? read : undefined);
    const bridge = createBraneViewBridge(view);
    await resolveReady();
    expect((await bridge.query(projectType.id, null)).records).toEqual([]);
    expect(calls).toHaveBeenLastCalledWith("domain_records.query", { record_type_id: projectType.id, limit: 50 });
    expect((await bridge.read(projectType.id, RECORD_ID)).document).toEqual({ name: "Trailer" });
    expect(calls).toHaveBeenLastCalledWith("domain_records.read", { record_type_id: projectType.id, record_id: RECORD_ID });
    expect(await bridge.present("domain_records.present_update", projectType.id, RECORD_ID)).toEqual({ outcome: "completed" });
    expect(calls).toHaveBeenLastCalledWith("domain_records.present_update", { record_type_id: projectType.id, record_id: RECORD_ID });
    calls.mockResolvedValueOnce({ outcome: "conflict" });
    expect(await bridge.present("domain_records.present_create", projectType.id)).toEqual({ outcome: "conflict" });
    expect(calls).toHaveBeenLastCalledWith("domain_records.present_create", { record_type_id: projectType.id });
    expect(bridge.requestsUsed()).toBe(4);
  });

  it("closes the view on invalid host data and reports a host that closed underneath it", async () => {
    const { view, dispose, resolveReady } = fakeView(async () => ({ bogus: true }));
    const bridge = createBraneViewBridge(view);
    await resolveReady();
    const closed = vi.fn();
    bridge.onClosed(closed);
    await expect(bridge.query(projectType.id, null)).rejects.toThrow("invalid view data");
    expect(closed).toHaveBeenCalledTimes(1);
    expect(dispose).toHaveBeenCalledTimes(1);
    expect(bridge.isReady()).toBe(false);
    await expect(bridge.read(projectType.id, RECORD_ID)).rejects.toThrow("unavailable");

    const gone = fakeView(async () => { throw Object.assign(new Error("The application view is closed."), { code: "view_closed" }); });
    const second = createBraneViewBridge(gone.view);
    await gone.resolveReady();
    const closedLater = vi.fn();
    second.onClosed(closedLater);
    await expect(second.present("domain_records.present_delete", projectType.id, RECORD_ID)).rejects.toThrow("closed");
    expect(closedLater).toHaveBeenCalledWith(expect.stringContaining("may have completed"));
    expect(second.isReady()).toBe(false);
  });

  it("refuses another view's bundle, unknown record types and more than sixteen pending requests", async () => {
    const other = fakeView(async () => page, "other.view.v1");
    const foreign = createBraneViewBridge(other.view);
    const closed = vi.fn();
    foreign.onClosed(closed);
    await other.resolveReady();
    expect(foreign.isReady()).toBe(false);
    expect(closed).toHaveBeenCalledWith(expect.stringContaining("another view"));

    const { view, resolveReady } = fakeView(() => new Promise(() => undefined));
    const bridge = createBraneViewBridge(view);
    await resolveReady();
    await expect(bridge.query("other.type.v1", null)).rejects.toThrow("record type is unavailable");
    const pending = Array.from({ length: 16 }, () => bridge.query(projectType.id, null));
    await expect(bridge.query(projectType.id, null)).rejects.toThrow("Too many requests");
    expect(pending).toHaveLength(16);
    bridge.dispose();
  });
});
