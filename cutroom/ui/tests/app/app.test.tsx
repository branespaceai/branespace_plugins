import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render } from "solid-js/web";
import { StudioWorkspace } from "../../src/app/workspaceHost";
import type { StudioBridge } from "../../src/bridge/client";
import { mediaType, projectType } from "../../src/app/config";
import type { Document, RecordPage, RecordRead, RecordSummary } from "../../src/bridge/validation";

const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { callback(0); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue(null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

function record(label: string, recordId: string, summary = "1080p\n30\ndraft"): RecordSummary {
  return { record_id: recordId, revision: 1, lifecycle_state: "active", label, summary, created_event_sequence: 1,
    created_at: "2026-10-16T12:00:00Z", changed_event_sequence: 1, changed_at: "2026-10-16T12:00:00Z" };
}
function fakeBridge(pages: Record<string, RecordPage>) {
  const query = vi.fn<StudioBridge["query"]>().mockImplementation((typeId) => Promise.resolve(pages[typeId] ?? { records: [] }));
  const read = vi.fn<StudioBridge["read"]>().mockImplementation((typeId, recordId) => Promise.resolve({
    record: { ...record("Trailer", recordId), declaring_plugin_id: "ai.branespace.cutroom", record_type_id: typeId, declaration_digest: `sha256:${"c".repeat(64)}` },
    document: (typeId === projectType.id ? { name: "Trailer", format: "vertical_1080x1920", frame_rate: "25", status: "draft", tags: ["promo"], description: "", notes: "" } : { name: "clip.mp4", kind: "video" }) as Document,
    corpus_revision: 2 } satisfies RecordRead));
  const present = vi.fn<StudioBridge["present"]>().mockResolvedValue({ outcome: "cancelled" });
  const bridge: StudioBridge = { query, read, present, isReady: () => true, requestsUsed: () => query.mock.calls.length + read.mock.calls.length,
    onReady: () => () => undefined, onClosed: () => () => undefined, dispose: () => undefined };
  return bridge;
}
function mount(bridge: StudioBridge) {
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <StudioWorkspace bridge={bridge} />, root));
}
function button(label: string): HTMLButtonElement {
  const element = [...document.querySelectorAll<HTMLButtonElement>("button")]
    .find((candidate) => candidate.getAttribute("aria-label") === label || candidate.textContent === label);
  if (!element) throw new Error(`Missing button: ${label}`);
  return element;
}

describe("studio application", () => {
  it("lists projects and media assets from both record types", async () => {
    const bridge = fakeBridge({ [projectType.id]: { records: [record("Trailer", "p1")] }, [mediaType.id]: { records: [record("clip.mp4", "m1", "video\nmp4")] } });
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Loaded 1 projects and 1 media assets."));
    expect(bridge.query).toHaveBeenCalledWith(projectType.id, null);
    expect(bridge.query).toHaveBeenCalledWith(mediaType.id, null);
    expect(document.querySelectorAll(".studio-row")).toHaveLength(2);
    expect(document.body.textContent).toContain("Requests 2 ·");
  });

  it("reads the selected project once and shows its format in the inspector and monitor", async () => {
    const bridge = fakeBridge({ [projectType.id]: { records: [record("Trailer", "p1")] } });
    mount(bridge);
    await vi.waitFor(() => expect(document.querySelector(".studio-row-main")).not.toBeNull());
    (document.querySelector(".studio-row-main") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Vertical (1080 x 1920)"));
    expect(bridge.read).toHaveBeenCalledWith(projectType.id, "p1");
    expect(document.body.textContent).toContain("25 fps");
    (document.querySelector(".studio-row-main") as HTMLButtonElement).click();
    await Promise.resolve();
    expect(bridge.read).toHaveBeenCalledTimes(1);
  });

  it("hands create, edit and remove to host forms and reports a cancelled outcome", async () => {
    const bridge = fakeBridge({ [projectType.id]: { records: [record("Trailer", "p1")] } });
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Loaded 1 projects"));
    button("New project").click();
    expect(bridge.present).toHaveBeenCalledWith("domain_records.present_create", projectType.id, undefined);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Operation cancelled."));
    button("Edit Trailer").click();
    expect(bridge.present).toHaveBeenLastCalledWith("domain_records.present_update", projectType.id, "p1");
    await vi.waitFor(() => expect(document.body.textContent).toContain("Operation cancelled."));
    button("Remove Trailer").click();
    expect(bridge.present).toHaveBeenLastCalledWith("domain_records.present_delete", projectType.id, "p1");
    expect(bridge.query).toHaveBeenCalledTimes(2);
  });

  it("refreshes after a completed form and keeps the record store authoritative", async () => {
    const bridge = fakeBridge({ [projectType.id]: { records: [] } });
    vi.mocked(bridge.present).mockResolvedValueOnce({ outcome: "completed" });
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("No projects yet."));
    vi.mocked(bridge.query).mockImplementation((typeId) => Promise.resolve(typeId === projectType.id ? { records: [record("Made in form", "p9")] } : { records: [] }));
    button("New project").click();
    await vi.waitFor(() => expect(document.body.textContent).toContain("Made in form"));
    expect(document.body.textContent).toContain("Saved in Branespace.");
  });

  it("collapses panels into rails, maximises a frame with the backquote key and exposes keyboard splitters", async () => {
    const bridge = fakeBridge({ [projectType.id]: { records: [] } });
    mount(bridge);
    await vi.waitFor(() => expect(document.body.textContent).toContain("Loaded 0 projects"));
    const main = document.querySelector<HTMLElement>("main.studio")!;
    expect(main.style.gridTemplateRows).toContain("252px");
    expect(document.querySelectorAll("[role='separator']")).toHaveLength(3);
    const browserSplitter = document.querySelector<HTMLElement>("[aria-label='Browser width']")!;
    expect(browserSplitter.getAttribute("aria-valuenow")).toBe("280");
    browserSplitter.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true }));
    expect(browserSplitter.getAttribute("aria-valuenow")).toBe("296");
    expect(document.body.textContent).toContain("Custom");
    const browser = document.querySelector<HTMLElement>("[data-panel='browser']")!;
    browser.querySelector<HTMLButtonElement>("[aria-label='Collapse panel']")!.click();
    expect(browser.closest<HTMLElement>(".studio-cell")!.hidden).toBe(true);
    const rail = document.querySelector<HTMLButtonElement>("[aria-label='Expand Browser']")!;
    expect(rail).not.toBeNull();
    rail.click();
    expect(browser.closest<HTMLElement>(".studio-cell")!.hidden).toBe(false);
    expect(document.querySelector("[aria-label='Expand Browser']")).toBeNull();
    const timeline = document.querySelector<HTMLElement>("[data-panel='timeline']")!;
    timeline.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "`" }));
    expect(main.getAttribute("data-maximized")).toBe("timeline");
    expect(document.querySelector<HTMLElement>(".studio-body")!.hidden).toBe(true);
    timeline.querySelector<HTMLButtonElement>("[aria-label='Restore panel']")!.click();
    expect(main.getAttribute("data-maximized")).toBeNull();
    expect(document.querySelector<HTMLElement>(".studio-body")!.hidden).toBe(false);
  });
});

describe("Studio frame fill", () => {
  // jsdom lays nothing out, so this reads the stylesheet the way the Shell's own layout tests do: the host document
  // ships no stylesheet, and a Studio that is 100vh tall only fills the frame when the body margin is cleared.
  const css = readFileSync(resolve(process.cwd(), "src/app/studio.css"), "utf8");
  const rule = (selector: string): string => {
    const start = css.indexOf(`${selector} {`);
    expect(start, `missing rule ${selector}`).toBeGreaterThanOrEqual(0);
    return css.slice(start, css.indexOf("}", start) + 1);
  };
  it("clears the host body margin so the 100vh Studio sits flush with the frame", () => {
    expect(rule("html, body")).toContain("margin: 0");
    expect(rule(".studio")).toContain("height: 100vh");
    expect(rule(".studio")).toContain("box-sizing: border-box");
    expect(rule(".studio-stacked")).toContain("min-height: 100vh");
  });
});
