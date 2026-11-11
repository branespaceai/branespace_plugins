/** Floating windows: the keyboard after a press in them, Escape meant for what they hold, and a frame that grows smaller. */
import { createRoot } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "../../src/app/App";
import { createMaterialSlots } from "../../src/app/materialSlots";
import { DocumentSession } from "../../src/app/session";
import { FloatingWindow } from "../../src/dialogs/FloatingWindow";
import { MaterialEditor } from "../../src/dialogs/MaterialEditor";
import { addNode } from "../../src/document/edits";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { encodeSceneFile } from "../../src/files/scene/sceneFile";
import { ComputeClient } from "../../src/platform/compute/client";
import { fakeView } from "../support/support";

let disposers: (() => void)[] = [];
const width = window.innerWidth, height = window.innerHeight;
// jsdom has no ResizeObserver; this one tells its observers when the test resizes the frame.
const observers = new Set<{ callback: ResizeObserverCallback; self: ResizeObserver }>();
globalThis.ResizeObserver = class {
  readonly #entry: { callback: ResizeObserverCallback; self: ResizeObserver };
  constructor(callback: ResizeObserverCallback) { this.#entry = { callback, self: this as unknown as ResizeObserver }; observers.add(this.#entry); }
  observe() {}
  unobserve() {}
  disconnect() { observers.delete(this.#entry); }
} as unknown as typeof ResizeObserver;
HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;
const frame = (w: number, h: number) => {
  Object.defineProperty(window, "innerWidth", { configurable: true, value: w });
  Object.defineProperty(window, "innerHeight", { configurable: true, value: h });
  window.dispatchEvent(new Event("resize"));
  for (const { callback, self } of [...observers]) callback([], self);
};
afterEach(() => { for (const dispose of disposers) dispose(); disposers = []; document.body.innerHTML = ""; frame(width, height); });

const key = (target: EventTarget, init: KeyboardEventInit) => target.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init }));
const box = (left: number, top: number, w: number, h: number) => ({ left, top, width: w, height: h, right: left + w, bottom: top + h, x: left, y: top, toJSON: () => ({}) }) as DOMRect;
/** A click as a browser makes it: the press, the focus moving to what takes it unless the press was prevented, the release. */
function click(target: Element) {
  const send = (type: string) => {
    const event = new PointerEvent(type, { bubbles: true, cancelable: true, clientX: 200, clientY: 200, button: 0, buttons: type === "pointerdown" ? 1 : 0, pointerId: 1, pointerType: "mouse" });
    target.dispatchEvent(event);
    return event;
  };
  if (!send("pointerdown").defaultPrevented) {
    const focusable = target.closest<HTMLElement>("[tabindex], button, input, select, textarea, a[href]");
    if (focusable) { if (!focusable.contains(document.activeElement)) focusable.focus(); } else (document.activeElement as HTMLElement | null)?.blur?.();
  }
  send("pointerup");
}

describe("keys after a press in a floating window", () => {
  it("go to the window: Delete leaves the object Edit UVWs edits, and 2 does not make it an editable mesh", async () => {
    const view = fakeView();
    const root = document.body.appendChild(document.createElement("div"));
    disposers.push(render(() => <App view={view.view} />, root));
    const prompt = () => root.querySelector(".sb-prompt")?.textContent;
    await vi.waitFor(() => expect(prompt()).toBe("Ready."));
    const blob = await encodeSceneFile(addNode(newScene(), nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70",
      modifiers: [{ id: "m1", kind: "unwrap", params: {} }] })), [], new ComputeClient());
    view.push({ outcome: "opened", name: "a.shumbark", mediaType: "application/vnd.branespace.shumbark", target: "t1", blob });
    key(window, { key: "o", code: "KeyO", ctrlKey: true });
    await vi.waitFor(() => expect(prompt()).toBe("Opened a.shumbark."));
    key(window, { key: "a", code: "KeyA", ctrlKey: true });
    [...root.querySelectorAll<HTMLButtonElement>('[role="tab"]')].find((tab) => tab.textContent === "Modify")!.click();
    [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent?.startsWith("Edit UVWs"))!.click();
    const canvas = document.querySelector<HTMLCanvasElement>(".sb-unwrap-editor .sb-unwrap-view")!;
    const undo = () => root.querySelector('[data-id="edit.undo"]')?.getAttribute("aria-label");
    click(canvas);
    key(document.activeElement ?? document.body, { key: "Delete", code: "Delete" });
    expect(root.querySelector(".sb-selection")?.textContent).toBe("1 Object Selected");
    key(document.activeElement ?? document.body, { key: "2", code: "Digit2" });
    expect(undo()).not.toBe("Undo Convert Box001 to Editable Mesh");
    expect(document.querySelector(".sb-unwrap-editor")).not.toBeNull();
  });
});

describe("Escape in the Material Editor", () => {
  function openEditor() {
    const session = new DocumentSession(new ComputeClient());
    const slots = createRoot((dispose) => { disposers.push(dispose); return createMaterialSlots(session, () => undefined); });
    const state = { closed: 0 };
    const root = document.body.appendChild(document.createElement("div"));
    disposers.push(render(() => <MaterialEditor session={session} slots={slots} onClose={() => { state.closed += 1; }} />, root));
    return { root, state };
  }
  const escape = (target: Element) => key(target, { key: "Escape", code: "Escape" });

  it("puts a field's text back and leaves the window open", () => {
    const { root, state } = openEditor();
    const field = [...root.querySelectorAll<HTMLLabelElement>(".sb-spinner-label")].find((label) => label.textContent?.startsWith("Glossiness"))!.querySelector("input")!;
    field.focus();
    field.value = "7";
    field.dispatchEvent(new InputEvent("input", { bubbles: true }));
    escape(field);
    expect(field.value).not.toBe("7");
    expect(state.closed).toBe(0);
  });

  it("closes an open dropdown, not the window", () => {
    const { root, state } = openEditor();
    root.querySelector("[aria-label='Diffuse Color map']")!.dispatchEvent(new PointerEvent("pointerdown", { bubbles: true, button: 0, pointerType: "mouse" }));
    const list = document.querySelector('[role="listbox"]')!;
    escape(list.contains(document.activeElement) ? document.activeElement! : list);
    expect(state.closed).toBe(0);
  });

  it("closes the window where nothing in it takes the key", () => {
    const { root, state } = openEditor();
    escape(root.querySelector(".sb-floating")!);
    expect(state.closed).toBe(1);
  });
});

describe("a frame that grows smaller", () => {
  it("takes a floating window along, its title bar in reach", () => {
    frame(1200, 800);
    const root = document.body.appendChild(document.createElement("div"));
    disposers.push(render(() => <FloatingWindow title="Rendered Frame" initial={{ x: 140, y: 88 }} onClose={() => undefined}><p>Picture</p></FloatingWindow>, root));
    const floating = root.querySelector<HTMLElement>(".sb-floating")!;
    floating.getBoundingClientRect = () => box(140, 88, 400, 300);
    const header = floating.querySelector(".sb-floating-header")!;
    // Dragged by its title bar as far to the right as it goes, its left edge 120 pixels inside the frame.
    for (const [type, x] of [["pointerdown", 200], ["pointermove", 1200], ["pointerup", 1200]] as const) {
      header.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: 100, button: 0, buttons: type === "pointerup" ? 0 : 1, pointerId: 1, pointerType: "mouse" }));
    }
    expect(floating.style.left).toBe("1080px");
    frame(800, 600);
    expect(Number.parseFloat(floating.style.left)).toBeLessThanOrEqual(800 - 120);
  });

  it("takes the Command Panel's width down to the room it has", async () => {
    frame(1600, 900);
    const root = document.body.appendChild(document.createElement("div"));
    disposers.push(render(() => <App view={fakeView().view} />, root));
    await vi.waitFor(() => expect(root.querySelector(".sb-prompt")?.textContent).toBe("Ready."));
    const bar = root.querySelector<HTMLElement>('[aria-label="Width of the Command Panel"]')!;
    const value = () => Number(bar.getAttribute("aria-valuenow"));
    key(bar, { key: "End" });
    expect(value()).toBe(1200);
    frame(1000, 900);
    expect(value()).toBe(600);
  });
});
