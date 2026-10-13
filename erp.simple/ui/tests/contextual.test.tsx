import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { ContextualApp } from "../src/contextual/App";
import { createContextBridge, protocol, type ContextBridge, type Document } from "../src/contextual/bridge";
import { config } from "../src/contextual/config";
import { cents, money, readRecord } from "../src/contextual/model";
import { applyAppearance, validateAppearance } from "../src/common/appearance";
const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  // Kobalte briefly positions its unregistered thumb at calc(NaN%). Browsers ignore
  // that invalid declaration; jsdom 29 throws instead. Keep the real slider behavior.
  const setProperty = CSSStyleDeclaration.prototype.setProperty;
  vi.spyOn(CSSStyleDeclaration.prototype, "setProperty").mockImplementation(function (this: CSSStyleDeclaration, name, value, priority) {
    if (value?.includes("NaN")) return;
    return setProperty.call(this, name, value, priority);
  });
});
afterEach(() => { cleanups.splice(0).forEach(cleanup => cleanup()); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });
const crm = config.kind === "crm";
function documentFixture(): Document { return crm ? { name: "Future opportunity", account_id: "account-1", amount_cents: 125099, probability_percent: 25, stage: "proposal", notes: "Preserve unedited notes", tags: ["priority"] } :
  { name: "Warehouse supplies", item_id: "item-1", warehouse_id: "warehouse-1", quantity_on_hand: 5, reorder_point: 10, status: "available", notes: "Preserve unedited notes", tags: ["priority"] }; }
function context(document = documentFixture(), revision = 3) { return { schema_version: 1,
  subject: { kind: "domain_record", declaring_plugin_id: config.pluginId, record_type_id: config.recordTypeId, record_id: "record-1", observed_revision: revision },
  record: { schema_version: 1, document, corpus_revision: revision, record: { record_id: "record-1", revision, label: "Presentation record", lifecycle_state: "active", declaring_plugin_id: config.pluginId, record_type_id: config.recordTypeId } } }; }
function fakeBridge() {
  const request = vi.fn<ContextBridge["request"]>().mockImplementation(async method => method === "context.read" ? { outcome: "completed", result: context() } : { outcome: "cancelled" });
  const bridge: ContextBridge = { request, ready: () => true, subscribe: () => () => {}, dispose: () => {} };
  return bridge;
}
function button(label: string) { const node = [...document.querySelectorAll<HTMLButtonElement>("button")].find(node => node.textContent === label); if (!node) throw Error(`Missing ${label}`); return node; }
function input(label: string) { const node = document.querySelector<HTMLInputElement>(`input[aria-label="${label}"]`); if (!node) throw Error(`Missing ${label}`); return node; }
function change(label: string, value: string) { const node = input(label); node.value = value; node.dispatchEvent(new Event("input", { bubbles: true })); }
const field = crm ? "Opportunity value" : "Quantity on hand";
async function mount(bridge: ContextBridge) { const root = document.createElement("div"); document.body.append(root); cleanups.push(render(() => <ContextualApp bridge={bridge} config={config} />, root)); await vi.waitFor(() => expect(input(field).disabled).toBe(false)); }
const appearance = { schema_version: 1, skin: "pearl", density: "comfortable", motion: "reduced", glass: false, roundness: 80 };

describe("contextual planner with real UIKit controls", () => {
  it("proposes a full document at the loaded revision, retaining unedited fields and the cancelled draft", async () => {
    const bridge = fakeBridge(); await mount(bridge);
    change(field, crm ? "2500.01" : "24");
    button("Review & save").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Save cancelled."));
    expect(bridge.request).toHaveBeenLastCalledWith("domain_records.propose_update", { expected_revision: 3, document: { ...documentFixture(), [crm ? "amount_cents" : "quantity_on_hand"]: crm ? 250001 : 24 } });
    expect(input(field).value).toBe(crm ? "2500.01" : "24");
    expect(bridge.request).toHaveBeenCalledTimes(2);
  });
  it("submits directly by keyboard without native form navigation in the opaque sandbox", async () => {
    const bridge = fakeBridge(); await mount(bridge); change(field, "42");
    expect(button("Review & save").type).toBe("button");
    input(field).dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(document.body.textContent).toContain("Save cancelled."));
    expect(vi.mocked(bridge.request).mock.calls.filter(call => call[0] === "domain_records.propose_update")).toHaveLength(1);
  });
  it("retains conflict drafts and only re-enables saving after explicit reload", async () => {
    const bridge = fakeBridge(); await mount(bridge);
    vi.mocked(bridge.request).mockResolvedValueOnce({ outcome: "conflict" });
    change(field, "42"); button("Review & save").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("changed elsewhere"));
    expect(input(field).value).toBe("42"); expect(button("Review & save").disabled).toBe(true);
    change(field, "43"); expect(button("Review & save").disabled).toBe(true);
    button("Discard draft & reload").click();
    await vi.waitFor(() => expect(input(field).value).toBe(crm ? "1250.99" : "5"));
    change(field, "44"); expect(button("Review & save").disabled).toBe(false);
  });
  it.each(["outcome_unknown", "missing_response"])("preserves uncertain save %s without retry, including after reload", async outcome => {
    const bridge = fakeBridge(); await mount(bridge);
    if (outcome === "missing_response") vi.mocked(bridge.request).mockRejectedValueOnce(new Error("Disconnected"));
    else vi.mocked(bridge.request).mockResolvedValueOnce({ outcome });
    change(field, "42"); button("Review & save").click();
    await vi.waitFor(() => expect(input(field).disabled).toBe(true));
    await vi.waitFor(() => expect(button("Discard draft & reload").disabled).toBe(false));
    expect(input(field).value).toBe("42"); expect(button("Review & save").disabled).toBe(true);
    button("Discard draft & reload").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Saving stays blocked"));
    expect(button("Review & save").disabled).toBe(true);
    expect(vi.mocked(bridge.request).mock.calls.filter(call => call[0] === "domain_records.propose_update")).toHaveLength(1);
  });
  it("reloads canonical values after confirmed save, retaining drafts if that read fails", async () => {
    const bridge = fakeBridge(); await mount(bridge);
    vi.mocked(bridge.request).mockResolvedValueOnce({ outcome: "completed" }).mockRejectedValueOnce(Error("Read temporarily unavailable"));
    change(field, "42"); button("Review & save").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Read temporarily unavailable"));
    expect(input(field).value).toBe("42");
    expect(bridge.request).toHaveBeenLastCalledWith("context.read");
  });
  it("keeps the draft, focus and DOM nodes across appearance updates", async () => {
    const bridge = fakeBridge(); await mount(bridge); change(field, "42"); const control = input(field); control.focus();
    applyAppearance(validateAppearance(appearance)); applyAppearance(validateAppearance({ ...appearance, skin: "eclipse", roundness: 120 }));
    expect(input(field)).toBe(control); expect(control.value).toBe("42"); expect(document.activeElement).toBe(control);
    expect(document.documentElement.dataset.skin).toBe("eclipse"); expect(document.documentElement.style.getPropertyValue("--br-roundness")).toBe("1.2");
  });
  it("blocks invalid numerical input and keeps domain-specific local planning behavior", async () => {
    const bridge = fakeBridge(); await mount(bridge);
    if (crm) {
      change(field, "1.001"); expect(button("Review & save").disabled).toBe(true);
      change(field, "1.00");
      const slider = document.querySelector<HTMLElement>('[role="slider"]')!;
      expect(slider).not.toBeNull();
      slider.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
      expect(input("Win probability (%)").value).toBe("26");
    } else {
      change("Planning target (local estimate)", "500"); expect(button("Review & save").disabled).toBe(true);
      change(field, "24"); button("Review & save").click();
      await vi.waitFor(() => expect(document.body.textContent).toContain("Save cancelled."));
      const values = vi.mocked(bridge.request).mock.calls.at(-1)![1]!;
      expect(values.document).not.toHaveProperty("planning_target");
    }
  });
});
class TestPort {
  onmessage: ((event: MessageEvent) => void) | null = null;
  onmessageerror: (() => void) | null = null;
  postMessage = vi.fn(); start = vi.fn(); close = vi.fn();
  receive(value: unknown) { this.onmessage?.({ data: value } as MessageEvent); }
}
function initialize() {
  const bridge = createContextBridge(config.viewTypeId); cleanups.push(() => bridge.dispose());
  const port = new TestPort(); window.dispatchEvent(new MessageEvent("message", { source: window.parent, ports: [port as unknown as MessagePort], data: { protocol, kind: "initialize", mount_nonce: "mount-1", view_type_id: config.viewTypeId } }));
  return { bridge, port };
}
function response(request: Record<string, unknown>, result?: unknown) { return { protocol, kind: "response", mount_nonce: "mount-1", request_id: request.request_id, method: request.method, outcome: "completed", ...(result === undefined ? {} : { result }) }; }
describe("strict contextual bridge and appearance", () => {
  it("supports an old host rejecting appearance subscription and retains context access", async () => {
    const { bridge, port } = initialize();
    const subscribe = port.postMessage.mock.calls[1][0];
    expect(subscribe).toMatchObject({ method: "host.appearance.subscribe" }); expect(subscribe).not.toHaveProperty("params");
    port.receive({ protocol, kind: "error", mount_nonce: "mount-1", request_id: subscribe.request_id, code: "invalid_request", message: "Unsupported method" });
    const read = bridge.request("context.read"); port.receive(response(port.postMessage.mock.calls.at(-1)![0], context()));
    await expect(read).resolves.toMatchObject({ outcome: "completed" }); expect(bridge.ready()).toBe(true);
  });
  it("applies exact nonce-bound appearance updates without emitting more requests", async () => {
    const { bridge, port } = initialize(); port.receive(response(port.postMessage.mock.calls[1][0], appearance)); await Promise.resolve();
    port.receive({ protocol, kind: "host_appearance_changed", mount_nonce: "mount-1", appearance: { ...appearance, skin: "eclipse" } });
    expect(document.documentElement.dataset.skin).toBe("eclipse"); expect(port.postMessage).toHaveBeenCalledTimes(2);
    port.receive({ protocol, kind: "host_appearance_changed", mount_nonce: "another-mount", appearance });
    expect(bridge.ready()).toBe(false);
  });
  it("rejects unsolicited mutation fields instead of accepting a false success", async () => {
    const { bridge, port } = initialize(); const operation = bridge.request("domain_records.propose_update", { expected_revision: 3, document: documentFixture() });
    const rejection = expect(operation).rejects.toThrow("Invalid bridge response");
    port.receive({ ...response(port.postMessage.mock.calls.at(-1)![0]), action: "execute" }); await rejection;
    expect(bridge.ready()).toBe(false);
  });
  it("rejects a non-string unknown outcome so the app keeps its uncertain-save lock", async () => {
    const { bridge, port } = initialize();
    const operation = bridge.request("domain_records.propose_update", { expected_revision: 3, document: documentFixture() });
    const rejection = expect(operation).rejects.toThrow("Invalid bridge response");
    port.receive({ ...response(port.postMessage.mock.calls.at(-1)![0]), outcome: ["outcome_unknown"] });
    await rejection;
    expect(bridge.ready()).toBe(false);
  });
  it.each([{ ...appearance, skin: ["pearl"] }, { ...appearance, roundness: 200 }, { ...appearance, extra: true }])("rejects malformed appearance %j", value => { expect(() => validateAppearance(value)).toThrow(); });
  it("converts currency without rounding above safe decimal precision", () => {
    expect(cents("90071992547409.91")).toBe(Number.MAX_SAFE_INTEGER);
    expect(money(Number.MAX_SAFE_INTEGER)).toBe("90071992547409.91");
    expect(cents("90071992547409.92")).toBeUndefined(); expect(cents("12.345")).toBeUndefined();
  });
  it("rejects array values masquerading as the planning-state enum", () => {
    const record = context({ ...documentFixture(), [crm ? "stage" : "status"]: [crm ? "proposal" : "available"] });
    expect(() => readRecord(record, config)).toThrow("invalid planning values");
  });
});
