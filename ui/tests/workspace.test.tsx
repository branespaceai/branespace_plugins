import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { WorkspaceApp } from "../src/workspace/App";
import { createWorkspaceBridge, protocol, type WorkspaceBridge } from "../src/workspace/bridge";
import { pluginId, recordTypes, viewTypeId } from "../src/workspace/config";
import type { RecordPage, RecordSummary } from "../src/workspace/validation";

const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class {
    observe() {}
    unobserve() {}
    disconnect() {}
  });
});
afterEach(() => {
  for (const cleanup of cleanups.splice(0)) cleanup();
  document.body.replaceChildren();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function record(label = "Example customer", recordId = "record-1"): RecordSummary {
  return { record_id: recordId, revision: 2, lifecycle_state: "active", label, summary: "An active account",
    created_event_sequence: 1, created_at: "2026-09-01T12:00:00Z",
    changed_event_sequence: 2, changed_at: "2026-09-02T12:00:00Z" };
}
function fakeBridge() {
  const query = vi.fn<WorkspaceBridge["query"]>().mockResolvedValue({ records: [record()] });
  const present = vi.fn<WorkspaceBridge["present"]>().mockResolvedValue({ outcome: "cancelled" });
  const bridge: WorkspaceBridge = { query, present, isReady: () => true,
    onReady: () => () => undefined, onClosed: () => () => undefined, dispose: () => undefined };
  return bridge;
}
function mount(bridge: WorkspaceBridge) {
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <WorkspaceApp bridge={bridge} />, root));
}
function button(label: string): HTMLButtonElement {
  const element = [...document.querySelectorAll<HTMLButtonElement>("button")]
    .find((candidate) => candidate.getAttribute("aria-label") === label || candidate.textContent === label);
  if (!element) throw new Error(`Missing button: ${label}`);
  return element;
}
async function ready() {
  await vi.waitFor(() => expect(button("Refresh records").disabled).toBe(false));
}

describe("workspace application", () => {
  it("searches only loaded rows and opens the existing host editor from a labelled icon", async () => {
    const bridge = fakeBridge();
    vi.mocked(bridge.query).mockResolvedValue({ records: [record(), record("Second company", "record-2")] });
    mount(bridge);
    await ready();
    expect(bridge.query).toHaveBeenCalledWith(recordTypes[0].id, null);
    expect(document.querySelectorAll("tbody tr")).toHaveLength(2);
    const input = document.querySelector<HTMLInputElement>('input[type="search"]')!;
    input.value = "second";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    expect(document.querySelectorAll("tbody tr")).toHaveLength(1);
    expect(document.body.textContent).toContain("1 of 2 on this page");
    button("Edit Second company").click();
    expect(bridge.present).toHaveBeenCalledWith("domain_records.present_update", recordTypes[0].id, "record-2");
    await ready();
    expect(document.body.textContent).toContain("Operation cancelled.");
    expect(bridge.query).toHaveBeenCalledTimes(1);
  });

  it("uses Kobalte tabs to change record type and clears page-local search", async () => {
    const bridge = fakeBridge();
    mount(bridge);
    await ready();
    const input = document.querySelector<HTMLInputElement>('input[type="search"]')!;
    input.value = "old page";
    input.dispatchEvent(new Event("input", { bubbles: true }));
    button(recordTypes[1].plural).click();
    await ready();
    expect(bridge.query).toHaveBeenLastCalledWith(recordTypes[1].id, null);
    expect(document.querySelector('[role="tab"][aria-selected="true"]')?.textContent).toBe(recordTypes[1].plural);
    expect(document.querySelector<HTMLInputElement>('input[type="search"]')?.value).toBe("");
  });

  it("commits cursor history only after a page arrives and retains prior rows on failure", async () => {
    const bridge = fakeBridge();
    vi.mocked(bridge.query).mockResolvedValueOnce({ records: [record()], next_cursor: "cursor-2" })
      .mockRejectedValueOnce(new Error("Temporary read failure."))
      .mockResolvedValueOnce({ records: [record("Second page")] });
    mount(bridge);
    await ready();
    button("Next page").click();
    await ready();
    expect(document.body.textContent).toContain("Page 1");
    expect(document.body.textContent).toContain("Previously loaded records are shown.");
    expect(button("Previous page").disabled).toBe(true);
    expect(document.body.textContent).toContain("Example customer");
    button("Next page").click();
    await ready();
    expect(document.body.textContent).toContain("Page 2");
    expect(button("Next page").disabled).toBe(true);
    button("Previous page").click();
    await ready();
    expect(bridge.query).toHaveBeenLastCalledWith(recordTypes[0].id, null);
  });

  it("retains uncertain outcome text without retrying or refreshing a possible mutation", async () => {
    const bridge = fakeBridge();
    vi.mocked(bridge.present).mockResolvedValue({ outcome: "outcome_unknown" });
    mount(bridge);
    await ready();
    button("Delete Example customer").click();
    await ready();
    expect(document.body.textContent).toContain("The operation outcome is unknown.");
    expect(bridge.present).toHaveBeenCalledTimes(1);
    expect(bridge.query).toHaveBeenCalledTimes(1);
  });

  it("reloads the first page only after the host confirms a completed operation", async () => {
    const bridge = fakeBridge();
    vi.mocked(bridge.present).mockResolvedValue({ outcome: "completed" });
    mount(bridge);
    await ready();
    button(`Create ${recordTypes[0].singular}`).click();
    await ready();
    expect(bridge.present).toHaveBeenCalledWith("domain_records.present_create", recordTypes[0].id, undefined);
    expect(bridge.query).toHaveBeenCalledTimes(2);
    expect(bridge.query).toHaveBeenLastCalledWith(recordTypes[0].id, null);
  });
});

class TestPort {
  onmessage: ((event: MessageEvent<unknown>) => void) | null = null;
  onmessageerror: (() => void) | null = null;
  postMessage = vi.fn();
  start = vi.fn();
  close = vi.fn();
  receive(value: unknown) { this.onmessage?.({ data: value } as MessageEvent<unknown>); }
}
function initializeBridge() {
  const bridge = createWorkspaceBridge();
  cleanups.push(() => bridge.dispose());
  const port = new TestPort();
  window.dispatchEvent(new MessageEvent("message", {
    source: window.parent, ports: [port as unknown as MessagePort],
    data: { protocol, kind: "initialize", mount_nonce: "mount-1", view_type_id: viewTypeId },
  }));
  return { bridge, port };
}
function response(request: Record<string, unknown>, result?: unknown) {
  return { protocol, kind: "response", mount_nonce: "mount-1", request_id: request.request_id,
    method: request.method, outcome: "completed", ...(result === undefined ? {} : { result }) };
}
const appearance = { schema_version: 1, skin: "pearl", density: "comfortable",
  motion: "reduced", glass: false, roundness: 80 };

describe("strict workspace bridge", () => {
  it("registers synchronously, requests appearance without record authority and applies subscribed changes", () => {
    const { bridge, port } = initializeBridge();
    expect(bridge.isReady()).toBe(true);
    expect(port.postMessage.mock.calls[0][0]).toEqual({ protocol, kind: "ready", mount_nonce: "mount-1" });
    const subscribe = port.postMessage.mock.calls[1][0];
    expect(subscribe).toEqual({ protocol, kind: "request", mount_nonce: "mount-1",
      request_id: "workspace-request-1", method: "host.appearance.subscribe" });
    port.receive(response(subscribe, appearance));
    expect(document.documentElement.dataset.skin).toBe("pearl");
    expect(document.documentElement.dataset.density).toBe("comfortable");
    port.receive({ protocol, kind: "host_appearance_changed", mount_nonce: "mount-1",
      appearance: { ...appearance, skin: "eclipse" } });
    expect(document.documentElement.dataset.skin).toBe("eclipse");
    expect(port.close).not.toHaveBeenCalled();
  });

  it("supports the old host's unsupported-subscription response without weakening record validation", async () => {
    const { bridge, port } = initializeBridge();
    port.receive({ protocol, kind: "error", mount_nonce: "mount-1", request_id: "workspace-request-1",
      code: "invalid_request", message: "Unsupported method." });
    const page = bridge.query(recordTypes[0].id, null);
    const request = port.postMessage.mock.calls.at(-1)![0];
    port.receive(response(request, { schema_version: 1, declaring_plugin_id: pluginId,
      record_type_id: recordTypes[0].id, declaration_digest: `sha256:${"a".repeat(64)}`,
      corpus_revision: 1, records: [record()] }));
    await expect(page).resolves.toEqual({ records: [record()], next_cursor: undefined } satisfies RecordPage);
    expect(bridge.isReady()).toBe(true);
  });

  it("fails closed on a wrong plugin's otherwise valid record page", async () => {
    const { bridge, port } = initializeBridge();
    const page = bridge.query(recordTypes[0].id, null);
    const rejection = expect(page).rejects.toThrow("invalid view data");
    const request = port.postMessage.mock.calls.at(-1)![0];
    port.receive(response(request, { schema_version: 1, declaring_plugin_id: "other.plugin",
      record_type_id: recordTypes[0].id, declaration_digest: `sha256:${"a".repeat(64)}`,
      corpus_revision: 1, records: [record()] }));
    await rejection;
    expect(port.close).toHaveBeenCalledOnce();
    expect(bridge.isReady()).toBe(false);
  });

  it.each([
    { outcome: "completed", values: {} },
    { outcome: "silently_saved" },
  ])("rejects malformed presentation receipts: %j", async (receipt) => {
    const { bridge, port } = initializeBridge();
    const operation = bridge.present("domain_records.present_update", recordTypes[0].id, "record-1");
    const rejection = expect(operation).rejects.toThrow("invalid presentation response");
    const request = port.postMessage.mock.calls.at(-1)![0];
    expect(request).toMatchObject({ record_type_id: recordTypes[0].id, record_id: "record-1" });
    expect(request).not.toHaveProperty("values");
    expect(request).not.toHaveProperty("expected_revision");
    port.receive({ ...response(request), ...receipt });
    await rejection;
    expect(port.close).toHaveBeenCalledOnce();
  });

  it("rejects mismatched appearance events", () => {
    const { bridge, port } = initializeBridge();
    port.receive({ protocol, kind: "host_appearance_changed", mount_nonce: "other-mount", appearance });
    expect(bridge.isReady()).toBe(false);
    expect(port.close).toHaveBeenCalledOnce();
  });
});
