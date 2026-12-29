import { afterEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { App } from "../../src/app/App";
import { ComputeClient } from "../../src/platform/compute/client";
import type { FileActionOutcome } from "../../src/platform/host/view";
import { addNode } from "../../src/document/edits";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";
import { fakeView } from "../support/support";

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });
// jsdom lacks ResizeObserver, which the Command Panel's tab indicator needs; nothing here resizes.
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

const press = (target: Element, type: string) =>
  target.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, button: 0, pointerId: 1, pointerType: "mouse" }));

function mount(view = fakeView()) {
  // jsdom has no WebGL; return null instead of logging "not implemented".
  HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;
  const root = document.createElement("div");
  document.body.append(root);
  dispose = render(() => <App view={view.view} />, root);
  return { root, ...view };
}

describe("Studio", () => {
  it("connects to the host and shows the main menu, viewports and status", async () => {
    const { root } = mount();
    expect([...root.querySelectorAll(".sb-menubar-trigger")].map((item) => item.textContent)).toEqual(
      ["File", "Edit", "Tools", "Group", "View", "Model", "Animation", "Materials", "Rendering", "AI", "Help"]);
    expect(root.querySelector(".sb-viewport-problem")?.textContent).toMatch(/could not create a WebGL2 context/);
    await vi.waitFor(() => expect(root.querySelector(".sb-prompt")?.textContent).toBe("Ready."));
    expect(root.querySelector(".sb-document")?.textContent).toBe("Untitled (not saved yet)");
    expect(root.querySelector(".sb-grid-label")?.textContent).toBe("Grid = 10");
  });

  it("asks the host for this window's own conversation from AI > Open Conversation", async () => {
    const openConversation = vi.fn();
    const base = fakeView();
    const agent = { openDocument: () => ({ finishPreview() {}, close() {} }), openConversation };
    const { root } = mount({ ...base, view: { ...base.view, agent } as typeof base.view });
    await vi.waitFor(() => expect(root.querySelector(".sb-prompt")?.textContent).toBe("Ready."));
    press(root.querySelector('.sb-menubar-trigger[data-menu="ai"]')!, "pointerdown");
    const item = await vi.waitFor(() => document.querySelector<HTMLElement>('[data-item="ai.conversation"]')!);
    expect(item.textContent).toBe("Open Conversation");
    expect(item.hasAttribute("data-disabled")).toBe(false);
    press(item, "pointerdown"); press(item, "pointerup"); item.click();
    await vi.waitFor(() => expect(openConversation).toHaveBeenCalledOnce());
  });

  it.each(["open", "save", "save_as"] as const)("dismisses File immediately for %s and stays closed when the dialog finishes", async (command) => {
    const host = fakeView();
    const menuOpen = () => document.querySelector(".sb-menu") !== null;
    let finish!: (result: FileActionOutcome) => void;
    const pending = new Promise<FileActionOutcome>((resolve) => { finish = resolve; });
    const dialog = vi.fn(() => {
      expect.soft(menuOpen()).toBe(false);
      return pending;
    });
    host.view.files[command === "open" ? "open" : "save"] = dialog;
    const { root } = mount(host);
    const prompt = () => root.querySelector(".sb-prompt")?.textContent;
    await vi.waitFor(() => expect(prompt()).toBe("Ready."));
    press(root.querySelector('[data-menu="file"]')!, "pointerdown");
    const item = document.querySelector<HTMLElement>(`[data-item="file.${command}"]`)!;
    if (command === "save_as") item.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    else { press(item, "pointerdown"); press(item, "pointerup"); }
    expect(menuOpen()).toBe(false);
    // Open needs the selecting gesture. Save waits for scene encoding first.
    if (command === "open") expect(dialog).toHaveBeenCalledOnce();
    else await vi.waitFor(() => expect(dialog).toHaveBeenCalledOnce());
    if (command === "open") finish({ outcome: "opened", name: "a.shumbark", mediaType: "application/vnd.branespace.shumbark",
      blob: await encodeSceneFile(newScene(), [], new ComputeClient()) });
    else if (command === "save") finish({ outcome: "saved", name: "a.shumbark" });
    else finish({ outcome: "cancelled" });
    const status = { open: "Opened a.shumbark.", save: "Saved a.shumbark.", save_as: "Save cancelled. Your changes are still here." };
    await vi.waitFor(() => expect(prompt()).toBe(status[command]));
    expect(menuOpen()).toBe(false);
    expect(dialog).toHaveBeenCalledOnce();
  });

  it("saves with Ctrl+S through the host's file dialog", async () => {
    const view = fakeView();
    const { root, calls, push } = mount(view);
    await vi.waitFor(() => expect(root.querySelector(".sb-prompt")?.textContent).toBe("Ready."));
    push({ outcome: "saved", name: "Untitled.shumbark", target: "t1" });
    window.dispatchEvent(new KeyboardEvent("keydown", { code: "KeyS", key: "s", ctrlKey: true, bubbles: true }));
    await vi.waitFor(() => expect(root.querySelector(".sb-prompt")?.textContent).toBe("Saved Untitled.shumbark."));
    const blob = calls.find((call) => call.action === "save")!.snapshot!.blob;
    expect((await decodeSceneFile(blob, new ComputeClient())).scene.name).toBe("Untitled");
    expect(root.querySelector(".sb-document")?.textContent).toBe("Untitled.shumbark");
  });

  it("closes Edit UVWs and its checker when another document opens, and undoes from inside the window", async () => {
    const { root, push } = mount();
    const prompt = () => root.querySelector(".sb-prompt")?.textContent;
    const key = (target: EventTarget, init: KeyboardEventInit) => target.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init }));
    const file = (kind: string, name: string) => encodeSceneFile(addNode(newScene(), nodeFromJson({ id: "n1", kind, name, color: "#1a9a70",
      modifiers: [{ id: "m1", kind: "unwrap", params: {} }] })), [], new ComputeClient());
    await vi.waitFor(() => expect(prompt()).toBe("Ready."));
    push({ outcome: "opened", name: "a.shumbark", mediaType: "application/vnd.branespace.shumbark", target: "t1", blob: await file("box", "Box001") });
    key(window, { key: "o", code: "KeyO", ctrlKey: true });
    await vi.waitFor(() => expect(prompt()).toBe("Opened a.shumbark."));
    key(window, { key: "a", code: "KeyA", ctrlKey: true });
    [...root.querySelectorAll<HTMLButtonElement>('[role="tab"]')].find((tab) => tab.textContent === "Modify")!.click();
    [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent?.startsWith("Edit UVWs"))!.click();
    const tool = (label: string) => [...document.querySelectorAll<HTMLButtonElement>(".sb-unwrap-editor button")].find((item) => item.textContent === label)!;
    const undo = () => root.querySelector('[data-id="edit.undo"]')?.getAttribute("aria-label");
    tool("Flatten Mapping").focus();
    tool("Flatten Mapping").click();
    expect(undo()).toBe("Undo Flatten Mapping (Box001)");
    key(document.activeElement!, { key: "z", code: "KeyZ", ctrlKey: true });
    expect(undo()).not.toBe("Undo Flatten Mapping (Box001)");
    tool("Checker").click();
    // Another document whose object has the same ids: the window does not carry over to it.
    push({ outcome: "opened", name: "b.shumbark", mediaType: "application/vnd.branespace.shumbark", target: "t2", blob: await file("sphere", "Sphere001") });
    key(window, { key: "o", code: "KeyO", ctrlKey: true });
    await new Promise((resolve) => setTimeout(resolve, 0));
    [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === "Discard Changes")?.click();
    await vi.waitFor(() => expect(prompt()).toBe("Opened b.shumbark."));
    expect(document.querySelector(".sb-unwrap-editor")).toBeNull();
  });

  it("works without a host and says that files need Branespace", async () => {
    HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;
    const root = document.createElement("div");
    document.body.append(root);
    dispose = render(() => <App />, root);
    await vi.waitFor(() => expect(root.querySelector(".sb-prompt")?.textContent).toMatch(/only when Branespace opens the Studio/));
  });

  it("never lets F5 reload the Studio, even while typing in a field", () => {
    const { root } = mount();
    const field = document.createElement("input");
    root.append(field);
    for (const target of [window, field] as const) {
      const event = new KeyboardEvent("keydown", { code: "F5", key: "F5", bubbles: true, cancelable: true });
      target.dispatchEvent(event);
      expect(event.defaultPrevented).toBe(true);
    }
    const reload = new KeyboardEvent("keydown", { code: "F5", key: "F5", ctrlKey: true, bubbles: true, cancelable: true });
    window.dispatchEvent(reload);
    expect(reload.defaultPrevented).toBe(false);
  });
});
