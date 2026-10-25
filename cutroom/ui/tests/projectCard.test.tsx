import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { pluginId, projectType } from "../src/app/config";
import type { ContextBridge } from "../src/contextual/bridge";
import type { ContextRead } from "../src/contextual/context";
import { parseProject, ProjectCard } from "../src/contextual/ProjectCard";

const DIGEST = `sha256:${"d".repeat(64)}`;
const cleanups: (() => void)[] = [];
beforeEach(() => { vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); });
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

export function contextRead(document: Record<string, unknown>, revision = 3, recordTypeId = projectType.id): ContextRead {
  return {
    subject: { kind: "domain_record", declaring_plugin_id: pluginId, record_type_id: recordTypeId, declaration_digest: DIGEST, record_id: "p1", observed_revision: revision },
    record: { record_id: "p1", revision, lifecycle_state: "active", label: String(document.name), summary: "", created_event_sequence: 1, created_at: "2026-10-17T08:00:00Z",
      changed_event_sequence: revision, changed_at: "2026-10-17T09:00:00Z", declaring_plugin_id: pluginId, record_type_id: recordTypeId, declaration_digest: DIGEST },
    document: document as ContextRead["document"], corpus_revision: 9, host: { theme: "light", display_mode: "inline" },
  };
}
export function fakeBridge(read: ContextRead | Error) {
  const listeners = { ready: new Set<() => void>(), closed: new Set<(message: string) => void>() };
  let ready = true;
  const readContext = vi.fn<ContextBridge["readContext"]>().mockImplementation(() => read instanceof Error ? Promise.reject(read) : Promise.resolve(read));
  const proposeUpdate = vi.fn<ContextBridge["proposeUpdate"]>().mockResolvedValue({ outcome: "cancelled" });
  const bridge: ContextBridge = { readContext, proposeUpdate, isReady: () => ready, requestsUsed: () => readContext.mock.calls.length + proposeUpdate.mock.calls.length,
    onReady: (listener) => { listeners.ready.add(listener); return () => listeners.ready.delete(listener); },
    onClosed: (listener) => { listeners.closed.add(listener); return () => listeners.closed.delete(listener); }, dispose: () => undefined };
  return { bridge, close: (message: string) => { ready = false; for (const listener of listeners.closed) listener(message); } };
}
function mount(bridge: ContextBridge) {
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <ProjectCard bridge={bridge} />, root));
}
const project = { name: "Product trailer", description: "Thirty seconds for the landing page.", format: "vertical_1080x1920", frame_rate: "25", status: "in_progress", tags: ["marketing", "q4"], notes: "Use take 3." };

describe("project card", () => {
  it("shows format, frame rate, status, tags, description and notes read through the bridge", async () => {
    const { bridge } = fakeBridge(contextRead(project));
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Vertical (1080 x 1920)"));
    const text = document.body.textContent!;
    for (const expected of ["Product trailer", "25 fps", "In progress", "marketing", "q4", "Thirty seconds for the landing page.", "Use take 3.", "Revision 3", "Change it with the Branespace form"]) expect(text).toContain(expected);
    expect(document.querySelector<HTMLElement>(".ctx-format")!.style.getPropertyValue("--ctx-aspect")).toBe("1080 / 1920");
    expect(bridge.readContext).toHaveBeenCalledTimes(1);
    expect(bridge.proposeUpdate).not.toHaveBeenCalled();
    expect([...document.querySelectorAll("button")].map((button) => button.textContent)).toEqual(["Reload latest"]);
  });
  it("reloads on request and reports a record that stopped matching the schema", async () => {
    const { bridge } = fakeBridge(contextRead(project));
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Product trailer"));
    vi.mocked(bridge.readContext).mockResolvedValueOnce(contextRead({ ...project, name: "Renamed", status: "rendered" }, 4));
    document.querySelector<HTMLButtonElement>("button")!.click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Renamed"));
    expect(document.body.textContent).toContain("Reloaded the latest revision.");
    expect(document.body.textContent).toContain("Revision 4");
    vi.mocked(bridge.readContext).mockResolvedValueOnce(contextRead({ ...project, format: "imax" }, 5));
    document.querySelector<HTMLButtonElement>("button")!.click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("The record field format is invalid."));
    expect(document.body.textContent).toContain("Renamed");
  });
  it("tells the user when the connection closes before or after a read", async () => {
    const { bridge, close } = fakeBridge(contextRead(project));
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Product trailer"));
    close("The host closed this view.");
    await vi.waitFor(() => expect(document.body.textContent).toContain("The host closed this view."));
    expect(document.querySelector<HTMLButtonElement>("button")!.disabled).toBe(true);
  });
  it("parses a project document strictly", () => {
    expect(parseProject(project).tags).toEqual(["marketing", "q4"]);
    expect(() => parseProject({ ...project, frame_rate: "23.976" })).toThrow("frame_rate");
    expect(() => parseProject({ ...project, tags: ["", "x"] })).toThrow("tags");
    expect(() => parseProject({ ...project, notes: 5 })).toThrow("notes");
  });
});

describe("custom project format", () => {
  it("parses a custom format with its size and shows it on the card; without a size the card says so", async () => {
    const custom = { ...project, format: "custom", custom_width: 1441, custom_height: 1440 };
    expect(parseProject(custom).custom_width).toBe(1441);
    expect(() => parseProject({ ...project, format: "cinema" })).toThrow("format");
    const { bridge } = fakeBridge(contextRead(custom));
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("1440 × 1440"));
    expect(document.body.textContent).toContain("Custom (1440 x 1440)");
    expect(document.querySelector<HTMLElement>(".ctx-format")!.style.getPropertyValue("--ctx-aspect")).toBe("1440 / 1440");
    for (const cleanup of cleanups.splice(0)) cleanup();
    document.body.replaceChildren();
    const { bridge: bare } = fakeBridge(contextRead({ ...project, format: "custom" }));
    mount(bare);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Custom (size not set)"));
    expect(document.body.textContent).toContain("Size not set");
  });
});
