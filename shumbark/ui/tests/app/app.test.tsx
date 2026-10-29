import { afterEach, describe, expect, it, vi } from "vitest";
import { render } from "solid-js/web";
import { App } from "../../src/app/App";
import { ComputeClient } from "../../src/platform/compute/client";
import { decodeSceneFile } from "../../src/files/scene/sceneFile";
import { fakeView } from "../support/support";

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; });
// jsdom lacks ResizeObserver, which the Command Panel's tab indicator needs; nothing here resizes.
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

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
      ["File", "Edit", "Tools", "Group", "View", "Model", "Animation", "Materials", "Rendering", "Help"]);
    expect(root.querySelector(".sb-viewport-problem")?.textContent).toMatch(/could not create a WebGL2 context/);
    await vi.waitFor(() => expect(root.querySelector(".sb-prompt")?.textContent).toBe("Ready."));
    expect(root.querySelector(".sb-document")?.textContent).toBe("Untitled (not saved yet)");
    expect(root.querySelector(".sb-grid-label")?.textContent).toBe("Grid = 10");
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
