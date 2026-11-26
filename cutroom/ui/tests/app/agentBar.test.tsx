import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { PREVIEW_LOCK } from "../../src/agent/preview";
import { projectType } from "../../src/app/config";
import { StudioWorkspace } from "../../src/app/workspaceHost";
import type { StudioBridge } from "../../src/bridge/client";
import type { Document, RecordRead, RecordSummary } from "../../src/bridge/validation";
import type { AppAgentDocument, BraneView } from "../../src/types/braneView";

type Handler = AppAgentDocument<{ offset: number }, { page: string }, unknown>;
const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { callback(0); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue(null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

/** A vertical 25 fps project in the Library: choosing it changes the cut's frame and rate. */
const trailer: RecordSummary = { record_id: "p1", revision: 1, lifecycle_state: "active", label: "Trailer", summary: "vertical\n25\ndraft", created_event_sequence: 1,
  created_at: "2026-10-16T12:00:00Z", changed_event_sequence: 1, changed_at: "2026-10-16T12:00:00Z" };
/** The Studio in a v6 host: records come from the bridge, the Agent's document from window.braneView. */
async function mount(withProject = false) {
  let handlers: Handler | undefined;
  const finishPreview = vi.fn();
  const view = { ready: Promise.resolve(), agent: { openDocument(document: Handler) { handlers = document; return { finishPreview, close: vi.fn() }; } } } as unknown as BraneView;
  vi.stubGlobal("braneView", view);
  const read = vi.fn<StudioBridge["read"]>().mockImplementation((typeId, recordId) => Promise.resolve({
    record: { ...trailer, record_id: recordId, declaring_plugin_id: "ai.branespace.cutroom", record_type_id: typeId, declaration_digest: `sha256:${"c".repeat(64)}` },
    document: { name: "Trailer", format: "vertical_1080x1920", frame_rate: "25", status: "draft", tags: [], description: "", notes: "" } as Document, corpus_revision: 2 } satisfies RecordRead));
  const bridge: StudioBridge = { query: vi.fn<StudioBridge["query"]>().mockImplementation((typeId) => Promise.resolve({ records: withProject && typeId === projectType.id ? [trailer] : [] })), read, present: vi.fn(),
    isReady: () => true, requestsUsed: () => 0, onReady: () => () => undefined, onClosed: () => () => undefined, dispose: () => undefined };
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <StudioWorkspace bridge={bridge} />, root));
  await vi.waitFor(() => expect(handlers).toBeDefined());
  const call = (previewId: string) => ({ revision: handlers!.revision(), signal: new AbortController().signal, previewId });
  const propose = (id: string, ...edits: unknown[]) => handlers!.propose({ edits }, call(id));
  return { handlers: handlers!, propose, finishPreview };
}
const bar = () => document.querySelector<HTMLElement>('[aria-label="Agent preview"]');
const press = (label: string) => [...bar()!.querySelectorAll("button")].find((button) => button.textContent === label)!.click();
const status = () => document.querySelector(".studio-status-text")!.textContent ?? "";
const toolbarButton = (label: string) => [...document.querySelectorAll<HTMLButtonElement>(".studio-toolbar-actions button")].find((button) => button.textContent === label)!;
const clips = () => [...document.querySelectorAll<HTMLElement>(".studio-clip")];
const title = (text: string, start_ms: number, extra: Record<string, unknown> = {}) => ({ op: "add_title", text, start_ms, duration_ms: 2000, ...extra });

describe("the Agent preview in the Studio", () => {
  it("lists the staged edits in the viewer and shows the staged cut on the timeline without disturbing the toolbar or the picture", async () => {
    const { handlers, propose, finishPreview } = await mount();
    const toolbar = document.querySelector(".studio-toolbar")!;
    const before = [...toolbar.children].map((child) => child.className);
    expect(handlers.label).toBe("Untitled cut");
    // A title made by hand first, so the timeline holds one clip the preview leaves alone and one it changes.
    toolbarButton("Title").click();
    await vi.waitFor(() => expect(clips()).toHaveLength(1));
    expect(await propose("p1", title("Evening Table", 6000), { op: "set_track", track: "A1", muted: true })).toEqual({ status: "previewed" });
    await vi.waitFor(() => expect(bar()).not.toBeNull());
    // The bar sits between the viewer's head and its picture, so it never covers what the person is asked to judge;
    // the toolbar keeps its brand, project and actions, so File, Undo and Render stay in reach.
    expect(bar()!.closest(".studio-viewer")).not.toBeNull();
    expect(bar()!.previousElementSibling!.className).toContain("studio-panel-head");
    expect(bar()!.nextElementSibling!.className).toContain("studio-monitor-stage");
    expect([...toolbar.children].map((child) => child.className)).toEqual(before);
    expect(bar()!.querySelector("strong")!.textContent).toBe("Agent preview · 2 edits");
    expect([...bar()!.querySelectorAll("li")].map((line) => line.textContent)).toEqual([expect.stringMatching(/^Add the title .Evening Table. on V2 at 6\.00 s for 2\.00 s$/), "Mute A1"]);
    // The timeline draws the cut as Apply would leave it: both titles, the staged one marked, the track switch marked on its head.
    expect(clips()).toHaveLength(2);
    expect(clips().map((clip) => clip.classList.contains("studio-clip-staged"))).toEqual([false, true]);
    expect([...document.querySelectorAll(".studio-track")].map((track) => track.classList.contains("studio-track-staged"))).toEqual([false, false, true, false]);
    expect(document.querySelector(".studio-timeline")!.classList.contains("studio-timeline-staged")).toBe(true);
    expect(document.querySelector(".studio-chip-agent")!.textContent).toBe("Agent preview");
    expect(status()).toContain("Agent preview: 2 edits");
    press("Apply");
    await vi.waitFor(() => expect(bar()).toBeNull());
    expect(finishPreview).toHaveBeenCalledWith("p1");
    expect(document.querySelector(".studio-clip-staged")).toBeNull();
    expect(document.querySelector(".studio-chip-agent")).toBeNull();
    expect(clips()).toHaveLength(2);
    expect(status()).toMatch(/Applied the Agent.s 2 edits\. One Undo reverts them all\./);
    (document.querySelector('[aria-label="Undo"]') as HTMLButtonElement).click();
    await vi.waitFor(() => expect(clips()).toHaveLength(1));
  });

  it("holds the person's edits while the preview waits, and lets them look around", async () => {
    const { propose } = await mount();
    toolbarButton("Title").click();
    await vi.waitFor(() => expect(clips()).toHaveLength(1));
    await propose("p1", title("Staged", 8000));
    await vi.waitFor(() => expect(bar()).not.toBeNull());
    // The toolbar, the keyboard and the track heads are refused with the reason; the cut keeps its one clip.
    toolbarButton("Shape").click();
    expect(status()).toBe(PREVIEW_LOCK);
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "Delete", bubbles: true, cancelable: true }));
    (document.querySelector('[aria-label="Undo"]') as HTMLButtonElement).click();
    expect(status()).toBe(PREVIEW_LOCK);
    const toggles = [...document.querySelectorAll<HTMLButtonElement>(".studio-track-toggle")];
    expect(toggles.length).toBeGreaterThan(0);
    expect(toggles.every((toggle) => toggle.disabled)).toBe(true);
    expect((document.querySelector('[aria-label="Split at playhead"]') as HTMLButtonElement).disabled).toBe(true);
    // A press on a staged clip scrubs the playhead instead of selecting or dragging it.
    const staged = document.querySelector<HTMLElement>(".studio-clip-staged")!;
    staged.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true, cancelable: true, button: 0, clientX: 40 }));
    window.dispatchEvent(new MouseEvent("pointerup", { bubbles: true }));
    expect(staged.classList.contains("studio-clip-selected")).toBe(false);
    expect(clips()).toHaveLength(2);
    press("Discard");
    await vi.waitFor(() => expect(bar()).toBeNull());
    expect(clips()).toHaveLength(1);
    expect(toggles.every((toggle) => !toggle.disabled)).toBe(true);
    toolbarButton("Shape").click();
    await vi.waitFor(() => expect(clips()).toHaveLength(2));
  });

  it("keeps the preview when a project is chosen in the Library, and follows the project's frame once the person has decided", async () => {
    const { propose, finishPreview } = await mount(true);
    const frame = () => document.querySelector(".studio-timeline .studio-panel-sub")!.textContent ?? "";
    await vi.waitFor(() => expect(document.querySelector(".studio-row-main")).not.toBeNull());
    expect(frame()).toContain("30 fps");
    await propose("p1", title("Staged", 0));
    await vi.waitFor(() => expect(bar()).not.toBeNull());
    // One click on a project: its name shows in the toolbar, and the cut would take its 1080 x 1920 at 25 fps.
    (document.querySelector(".studio-row-main") as HTMLButtonElement).click();
    await vi.waitFor(() => expect(document.querySelector(".studio-toolbar-name")!.textContent).toBe("Trailer"));
    await Promise.resolve();
    // The preview is what the hold protects: the cut keeps its frame until the person has applied or discarded it.
    expect(bar()).not.toBeNull();
    expect(finishPreview).not.toHaveBeenCalled();
    expect(frame()).toContain("30 fps");
    expect(frame()).toContain("1920×1080");
    press("Apply");
    await vi.waitFor(() => expect(frame()).toContain("25 fps"));
    expect(frame()).toContain("1080×1920");
    expect(clips()).toHaveLength(1);
    expect(finishPreview).toHaveBeenCalledWith("p1");
  });

  it("keeps Space on the bar's buttons, and gives the timeline room for material staged far after the cut", async () => {
    const { propose } = await mount();
    await propose("p3", title("Closing", 45_000));
    await vi.waitFor(() => expect(bar()).not.toBeNull());
    // The monitor around the bar takes Space for play and pause. On Apply and Discard it must stay the button's own key.
    const space = () => new KeyboardEvent("keydown", { key: " ", bubbles: true, cancelable: true });
    const onApply = space();
    [...bar()!.querySelectorAll("button")].find((button) => button.textContent === "Apply")!.dispatchEvent(onApply);
    expect(onApply.defaultPrevented).toBe(false);
    const onTransport = space();
    document.querySelector('.studio-monitor [aria-label="Go to start"]')!.dispatchEvent(onTransport);
    expect(onTransport.defaultPrevented).toBe(true);
    // The empty cut draws thirty seconds; the staged title at 45 s must still be inside the lanes.
    const staged = document.querySelector<HTMLElement>(".studio-clip-staged")!;
    const body = document.querySelector<HTMLElement>(".studio-timeline-body")!;
    expect(parseFloat(body.style.width)).toBeGreaterThan(parseFloat(staged.style.left) + parseFloat(staged.style.width));
  });

  it("discards staged edits without touching the cut", async () => {
    const { propose, finishPreview } = await mount();
    await propose("p2", title("Harbour Lights", 0, { duration_ms: 3000 }));
    await vi.waitFor(() => expect(bar()).not.toBeNull());
    expect(bar()!.querySelector("strong")!.textContent).toBe("Agent preview");
    press("Discard");
    await vi.waitFor(() => expect(bar()).toBeNull());
    expect(finishPreview).toHaveBeenCalledWith("p2");
    expect(clips()).toHaveLength(0);
    expect((document.querySelector('[aria-label="Undo"]') as HTMLButtonElement).disabled).toBe(true);
  });
});
