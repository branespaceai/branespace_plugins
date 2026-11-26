import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import type { TitleChange } from "../../src/app/agentPreview";
import { StudioWorkspace } from "../../src/app/workspaceHost";
import type { StudioBridge } from "../../src/bridge/client";
import type { AppAgentDocument, BraneView } from "../../src/types/braneView";

type Handler = AppAgentDocument<{ offset: number }, { page: string }, TitleChange>;
const cleanups: (() => void)[] = [];
beforeEach(() => {
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => { callback(0); return 1; });
  vi.stubGlobal("cancelAnimationFrame", () => undefined);
  HTMLCanvasElement.prototype.getContext = vi.fn().mockReturnValue(null) as unknown as typeof HTMLCanvasElement.prototype.getContext;
});
afterEach(() => { for (const cleanup of cleanups.splice(0)) cleanup(); document.body.replaceChildren(); vi.restoreAllMocks(); vi.unstubAllGlobals(); });

/** The Studio in a v6 host: records come from the bridge, the Agent's document from window.braneView. */
async function mount() {
  let handlers: Handler | undefined;
  const finishPreview = vi.fn();
  const view = { ready: Promise.resolve(), agent: { openDocument(document: Handler) { handlers = document; return { finishPreview, close: vi.fn() }; } } } as unknown as BraneView;
  vi.stubGlobal("braneView", view);
  const bridge: StudioBridge = { query: vi.fn().mockResolvedValue({ records: [] }), read: vi.fn(), present: vi.fn(), isReady: () => true, requestsUsed: () => 0,
    onReady: () => () => undefined, onClosed: () => () => undefined, dispose: () => undefined };
  const root = document.createElement("div");
  document.body.append(root);
  cleanups.push(render(() => <StudioWorkspace bridge={bridge} />, root));
  await vi.waitFor(() => expect(handlers).toBeDefined());
  const call = (previewId: string) => ({ revision: handlers!.revision(), signal: new AbortController().signal, previewId });
  return { handlers: handlers!, call, finishPreview };
}
const bar = () => document.querySelector<HTMLElement>('[aria-label="Agent preview"]');
const press = (label: string) => [...bar()!.querySelectorAll("button")].find((button) => button.textContent === label)!.click();

describe("the Agent preview in the Studio", () => {
  it("shows a staged title in the viewer and on the timeline without disturbing the toolbar or the picture", async () => {
    const { handlers, call, finishPreview } = await mount();
    const toolbar = document.querySelector(".studio-toolbar")!;
    const before = [...toolbar.children].map((child) => child.className);
    expect(handlers.label).toBe("Untitled cut");
    expect(await handlers.propose({ text: "Evening Table", track: 0, start_us: 3_000_000, duration_us: 2_000_000 }, call("p1"))).toEqual({ status: "previewed" });
    await vi.waitFor(() => expect(bar()).not.toBeNull());
    // The bar sits between the viewer's head and its picture, so it never covers what the person is asked to judge;
    // the toolbar keeps its brand, project and actions, so File, Undo and Render stay in reach.
    expect(bar()!.closest(".studio-viewer")).not.toBeNull();
    expect(bar()!.previousElementSibling!.className).toContain("studio-panel-head");
    expect(bar()!.nextElementSibling!.className).toContain("studio-monitor-stage");
    expect([...toolbar.children].map((child) => child.className)).toEqual(before);
    expect(bar()!.textContent).toContain("Evening Table");
    expect(bar()!.textContent).toContain("on V2 at 3.00 s for 2.00 s");
    const ghost = document.querySelector<HTMLElement>(".studio-clip-ghost")!;
    expect(ghost.parentElement!.getAttribute("data-track")).toBe("0");
    expect(ghost.textContent).toBe("Evening Table");
    expect(document.querySelectorAll(".studio-clip:not(.studio-clip-ghost)")).toHaveLength(0);
    expect(document.querySelector(".studio-status-text")!.textContent).toContain("Agent preview");
    press("Apply");
    await vi.waitFor(() => expect(bar()).toBeNull());
    expect(finishPreview).toHaveBeenCalledWith("p1");
    expect(document.querySelector(".studio-clip-ghost")).toBeNull();
    expect(document.querySelectorAll(".studio-clip")).toHaveLength(1);
    expect(document.querySelector(".studio-status-text")!.textContent).toContain("One Undo removes it.");
  });

  it("keeps Space on the bar's buttons, and gives the timeline room for a title staged far after the cut", async () => {
    const { handlers, call } = await mount();
    await handlers.propose({ text: "Closing", track: 0, start_us: 45_000_000, duration_us: 2_000_000 }, call("p3"));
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
    const ghost = document.querySelector<HTMLElement>(".studio-clip-ghost")!;
    const body = document.querySelector<HTMLElement>(".studio-timeline-body")!;
    expect(parseFloat(body.style.width)).toBeGreaterThan(parseFloat(ghost.style.left) + parseFloat(ghost.style.width));
  });

  it("discards a staged title without touching the cut", async () => {
    const { handlers, call, finishPreview } = await mount();
    await handlers.propose({ text: "Harbour Lights", track: 0, start_us: 0, duration_us: 3_000_000 }, call("p2"));
    await vi.waitFor(() => expect(bar()).not.toBeNull());
    press("Discard");
    await vi.waitFor(() => expect(bar()).toBeNull());
    expect(finishPreview).toHaveBeenCalledWith("p2");
    expect(document.querySelectorAll(".studio-clip")).toHaveLength(0);
    expect((document.querySelector('[aria-label="Undo"]') as HTMLButtonElement).disabled).toBe(true);
  });
});
