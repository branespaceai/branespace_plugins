import { afterEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { TileApp, failureText } from "../src/tile/App";
import { BridgeError, createTileBridge, protocol, type TileBridge } from "../src/tile/bridge";
import { geometry } from "../src/tile/chart";
import { ago, config, readEntity } from "../src/tile/model";

const cleanups: (() => void)[] = [];
afterEach(() => { cleanups.splice(0).forEach(cleanup => cleanup()); document.body.replaceChildren(); vi.restoreAllMocks(); });

function entity(overrides: Record<string, unknown> = {}) {
  return {
    attributes: [
      { name: "friendly_name", value: "Kitchen temperature" }, { name: "unit_of_measurement", value: "C" },
      { name: "device_class", value: "temperature" }, { name: "state_class", value: "measurement" },
    ],
    availability: "available", digest: "[\"Kitchen\",\"Sensor\",\"C\"]", domain: "sensor",
    entity_id: "sensor.kitchen_temperature", identity_key: "abc", instance_record_id: "00000000-0000-5000-8000-000000000000",
    last_changed: "2026-11-28T11:58:00Z", last_updated: "2026-11-28T11:58:00Z", name: "Kitchen temperature",
    observed_at: "2026-11-28T12:00:00Z", state: "21.5", unit: "C", area_name: "Kitchen", device_name: "Sensor",
    recent_24h: {
      unit: "C", truncated: false,
      summary: { count: "3", first: "20.0", last: "21.5", max: "22.0", min: "20.0" },
      points: [["2026-11-27T13:00:00Z", "20.0"], ["2026-11-28T00:00:00Z", "22.0"], ["2026-11-28T11:58:00Z", "21.5"]],
    },
    ...overrides,
  };
}
function context(document: Record<string, unknown>) {
  return {
    schema_version: 1,
    subject: { kind: "domain_record", declaring_plugin_id: config.pluginId, record_type_id: config.recordTypeId, record_id: "rec-1", observed_revision: 4 },
    record: { schema_version: 1, document, corpus_revision: 9,
      record: { record_id: "rec-1", revision: 4, label: "x", lifecycle_state: "active", declaring_plugin_id: config.pluginId, record_type_id: config.recordTypeId } },
  };
}
function fakeBridge(document: Record<string, unknown> = entity()) {
  const request = vi.fn<TileBridge["request"]>().mockResolvedValue({ outcome: "completed", result: context(document) });
  const bridge: TileBridge = { request, ready: () => true, subscribe: () => () => {}, dispose: () => {} };
  return bridge;
}
async function mount(bridge: TileBridge) {
  const root = document.createElement("div"); document.body.append(root);
  cleanups.push(render(() => <TileApp bridge={bridge} />, root));
  await vi.waitFor(() => expect(document.querySelector(".tile-status")?.textContent).not.toMatch(/Reading|Connecting/));
}
const text = () => document.body.textContent ?? "";

describe("device tile", () => {
  it("shows state, unit, place, change time, attributes and the chart from one read", async () => {
    const bridge = fakeBridge(); await mount(bridge);
    expect(bridge.request).toHaveBeenCalledTimes(1);
    expect(bridge.request).toHaveBeenCalledWith("context.read");
    expect(document.querySelector("h1")?.textContent).toBe("Kitchen temperature");
    expect(text()).toContain("Kitchen / Sensor");
    expect(document.querySelector(".tile-value")?.textContent).toBe("21.5C");
    expect(text()).toContain("Available, changed 2 min ago");
    expect(text()).toContain("Device class");
    expect(text()).not.toContain("Friendly name");
    expect(document.querySelector(".tile-chart__line")?.getAttribute("d")).toMatch(/^M[\d.]+ [\d.]+ L/);
    expect(document.querySelector("svg")?.getAttribute("aria-label")).toBe("Last 24 hours: low 20.0 C, high 22.0 C, 3 readings");
    expect(text()).toContain("3 readings in the last 24 hours.");
    expect(text()).toContain("Read only. Nothing here changes Home Assistant or a device.");
  });
  it("explains missing charts for text states and unavailable history", async () => {
    await mount(fakeBridge(entity({ state: "on", unit: undefined, recent_24h: undefined, domain: "light" })));
    expect(text()).toContain("No chart: this state is not a number.");
    expect(document.querySelector("svg")).toBeNull();
    document.body.replaceChildren();
    await mount(fakeBridge(entity({ recent_24h: undefined })));
    expect(text()).toContain("No 24 hour chart: the history was unavailable.");
  });
  it("renders integration text as text, never as markup", async () => {
    await mount(fakeBridge(entity({ name: "<img src=x onerror=alert(1)>", state: "<b>on</b>" })));
    expect(document.querySelector("img")).toBeNull();
    expect(document.querySelector("b")).toBeNull();
    expect(document.querySelector("h1")?.textContent).toBe("<img src=x onerror=alert(1)>");
  });
  it("refreshes with another read and maps failures to fixed messages", async () => {
    const bridge = fakeBridge(); await mount(bridge);
    vi.mocked(bridge.request).mockRejectedValueOnce(new BridgeError("not_current"));
    [...document.querySelectorAll("button")].find(node => node.textContent === "Refresh")!.click();
    await vi.waitFor(() => expect(text()).toContain("The source changed. Close and reopen this tile."));
    expect(bridge.request).toHaveBeenCalledTimes(2);
    expect(failureText(new BridgeError("unavailable"))).toContain("Source unavailable");
    expect(failureText(new BridgeError("deadline_exceeded"))).toContain("did not answer in time");
  });
  it("refuses records of another plugin, type or identity", () => {
    const value = context(entity());
    expect(() => readEntity({ ...value, subject: { ...value.subject, declaring_plugin_id: "other" } })).toThrow();
    expect(() => readEntity({ ...value, subject: { ...value.subject, record_id: "rec-2" } })).toThrow();
    expect(() => readEntity(context(entity({ attributes: "x" })))).toThrow();
    expect(() => readEntity(context(entity({ recent_24h: { points: [["a"]], summary: {}, truncated: false } })))).toThrow();
  });
  it("computes chart geometry inside the frame and relative change times", () => {
    const chart = readEntity(context(entity())).chart!;
    const shape = geometry(chart, Date.parse("2026-11-28T12:00:00Z"));
    expect(shape.first[0]).toBeGreaterThan(0); expect(shape.last[0]).toBeLessThanOrEqual(320);
    expect(ago("2026-11-28T09:00:00Z", "2026-11-28T12:00:00Z")).toBe("changed 3 h ago");
    expect(ago("bad", "2026-11-28T12:00:00Z")).toBe("");
  });
});

class TestPort {
  onmessage: ((event: MessageEvent) => void) | null = null;
  onmessageerror: (() => void) | null = null;
  postMessage = vi.fn(); start = vi.fn(); close = vi.fn();
  receive(value: unknown) { this.onmessage?.({ data: value } as MessageEvent); }
}

describe("bridge v3 handshake", () => {
  it("answers initialize with ready, subscribes to appearance and keeps error codes", async () => {
    const bridge = createTileBridge(config.viewTypeId); cleanups.push(() => bridge.dispose());
    const port = new TestPort();
    window.dispatchEvent(new MessageEvent("message", { source: window.parent, ports: [port as unknown as MessagePort],
      data: { protocol, kind: "initialize", mount_nonce: "mount-1", view_type_id: config.viewTypeId } }));
    expect(bridge.ready()).toBe(true);
    expect(port.postMessage.mock.calls[0][0]).toEqual({ protocol, kind: "ready", mount_nonce: "mount-1" });
    expect(port.postMessage.mock.calls[1][0]).toMatchObject({ kind: "request", method: "host.appearance.subscribe" });
    const read = bridge.request("context.read");
    const id = port.postMessage.mock.calls[2][0].request_id;
    port.receive({ protocol, kind: "error", mount_nonce: "mount-1", request_id: id, code: "not_found", message: "x" });
    await expect(read).rejects.toMatchObject({ code: "not_found" });
  });
  it("ignores initialize messages for another view type", () => {
    const bridge = createTileBridge(config.viewTypeId); cleanups.push(() => bridge.dispose());
    window.dispatchEvent(new MessageEvent("message", { source: window.parent, ports: [new TestPort() as unknown as MessagePort],
      data: { protocol, kind: "initialize", mount_nonce: "m", view_type_id: "other.view.v1" } }));
    expect(bridge.ready()).toBe(false);
  });
});

describe("source hygiene", () => {
  it("has no network, storage, credential or markup injection in the tile source", () => {
    const folder = join(__dirname, "../src/tile");
    const source = readdirSync(folder).map(name => readFileSync(join(folder, name), "utf8")).join("\n");
    for (const pattern of [/\bfetch\(/, /XMLHttpRequest/, /WebSocket/, /localStorage/, /sessionStorage/, /indexedDB/,
      /document\.cookie/, /innerHTML/, /\bBearer\b/, /Authorization/, /\beval\(/, /new Function/, /import\(/, /sendBeacon/]) {
      expect(source).not.toMatch(pattern);
    }
    expect([...source].every(char => char === "\n" || (char >= " " && char <= "~"))).toBe(true);
  });
});
