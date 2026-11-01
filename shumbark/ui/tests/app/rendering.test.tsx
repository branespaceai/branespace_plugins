/** Renders while one is under way, ranges cancelled or closed before a frame is traced, and Render Setup's hidden fields. */
import { render } from "solid-js/web";
import { afterEach, describe, expect, it, vi } from "vitest";

const made: unknown[] = [];
vi.mock("../../src/render/render", async (importOriginal) => {
  const original = await importOriginal<typeof import("../../src/render/render")>();
  /** A scanline renderer whose frames take their time (maps decoding, a large picture): none finishes here. */
  class SlowRenderer {
    constructor() { made.push(this); }
    render() { return new Promise(() => undefined); }
    dispose() { /* nothing held */ }
  }
  return { ...original, FrameRenderer: SlowRenderer, pngOf: async () => new Blob(["png"], { type: "image/png" }) };
});
vi.mock("../../src/render/trace", async (importOriginal) => {
  const original = await importOriginal<typeof import("../../src/render/trace")>();
  /** The Path Tracer's contract without a graphics card: frame 0 traces at once; later frames prepare until stopped, then give back 0 samples. */
  class Tracer {
    trace(input: { frame?: number; settings: { width: number; height: number; transparent: boolean } }, canvas: HTMLCanvasElement, stopped: () => boolean) {
      const result = (samples: number) => ({ canvas, width: input.settings.width, height: input.settings.height, milliseconds: 5, supersample: 1, transparent: input.settings.transparent, samples });
      if (!input.frame) return Promise.resolve(result(16));
      return new Promise((resolve) => { const wait = () => (stopped() ? resolve(result(0)) : setTimeout(wait, 2)); wait(); });
    }
    dispose() { /* nothing held */ }
  }
  return { ...original, PathTracer: Tracer };
});

const { App } = await import("../../src/app/App");
const { RenderSetupDialog } = await import("../../src/dialogs/RenderDialogs");
const { ComputeClient } = await import("../../src/platform/compute/client");
const { DEFAULT_RENDER, newScene } = await import("../../src/document/scene");
const { encodeSceneFile } = await import("../../src/files/scene/sceneFile");
const { fakeView } = await import("../support/support");

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.innerHTML = ""; made.length = 0; vi.unstubAllGlobals(); });
globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as unknown as typeof ResizeObserver;

/** The Studio with a scene of the given render settings open; `key` presses keys on the page. */
async function studio(render: Partial<typeof DEFAULT_RENDER>) {
  HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => setTimeout(() => callback(performance.now()), 0));
  const view = fakeView();
  const root = document.body.appendChild(document.createElement("div"));
  dispose = renderApp(root, view.view);
  const prompt = () => root.querySelector(".sb-prompt")?.textContent;
  const key = (init: KeyboardEventInit) => window.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init }));
  await vi.waitFor(() => expect(prompt()).toBe("Ready."));
  const scene = newScene();
  const blob = await encodeSceneFile({ ...scene, render: { ...scene.render, ...render } }, [], new ComputeClient());
  view.push({ outcome: "opened", name: "a.shumbark", mediaType: "application/vnd.branespace.shumbark", target: "t1", blob });
  key({ key: "o", code: "KeyO", ctrlKey: true });
  await vi.waitFor(() => expect(prompt()).toBe("Opened a.shumbark."));
  return { prompt, key };
}
const renderApp = (root: HTMLElement, view: ReturnType<typeof fakeView>["view"]) => render(() => <App view={view} />, root);
const notes = () => [...document.querySelectorAll(".sb-frame-buffer .sb-frame-note")].map((item) => item.textContent);

describe("Render while a range's first frame is still being drawn", () => {
  it("is refused rather than starting a second sequence", async () => {
    const { prompt, key } = await studio({ timeOutput: "segment", everyNth: 50 });
    key({ key: "F9", code: "F9" });
    await vi.waitFor(() => expect(made.length).toBe(1));
    expect(prompt()).toBe("Rendering 3 frames of Perspective…");
    key({ key: "F9", code: "F9" });
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(made.length).toBe(1);
    expect(prompt()).toBe("A rendering is in progress; cancel it in the Rendered Frame window first.");
  });
});

describe("a path-traced range stopped while a frame prepares", () => {
  const traced = { renderer: "path_tracer", samples: 16, timeOutput: "segment", everyNth: 50 } as const;

  it("keeps the frames traced, not the one that never got a sample, when cancelled", async () => {
    const { prompt, key } = await studio(traced);
    key({ key: "F9", code: "F9" });
    await vi.waitFor(() => expect(notes()).toContain("Rendering frame 2 of 3…"));
    [...document.querySelectorAll<HTMLButtonElement>(".sb-frame-buffer button")].find((item) => item.textContent === "Cancel")!.click();
    await vi.waitFor(() => expect(prompt()).toMatch(/^Rendering stopped after/));
    expect(prompt()).toBe("Rendering stopped after 1 of 3 frames.");
    expect(document.querySelector<HTMLInputElement>('.sb-frame-buffer input[aria-label="Rendered frame"]')!.max).toBe("0");
  });

  it("stops when its window is closed, and the window stays closed", async () => {
    const { prompt, key } = await studio(traced);
    key({ key: "F9", code: "F9" });
    await vi.waitFor(() => expect(notes()).toContain("Rendering frame 2 of 3…"));
    document.querySelector<HTMLButtonElement>(".sb-frame-buffer .sb-floating-close")!.click();
    await vi.waitFor(() => expect(prompt()).toBe("Rendering stopped after 1 of 3 frames."));
    expect(document.querySelector(".sb-frame-buffer")).toBeNull();
  });
});

describe("Render Setup", () => {
  it("renders the current frame once Single is chosen, whatever the hidden range fields hold", () => {
    const applied: { timeOutput: string; rangeStart: number }[] = [];
    const { extra: _, ...initial } = DEFAULT_RENDER;
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => <RenderSetupDialog initial={{ ...initial, timeOutput: "range" }} time={{ start: 0, end: 100 }} viewLabel="Perspective"
      onApply={(settings) => applied.push(settings)} onClose={() => undefined} />, root);
    const field = (label: string) => [...document.querySelectorAll<HTMLLabelElement>("label.sb-field")].find((item) => item.querySelector(".br-label")?.textContent === label)?.querySelector("input");
    const from = field("From frame")!;
    // Half-way through typing a new range (From 150, To still at 100), back to Single.
    from.value = "150";
    from.dispatchEvent(new InputEvent("input", { bubbles: true }));
    [...document.querySelectorAll<HTMLLabelElement>("label.sb-check")].find((item) => item.textContent === "Single (the current frame)")!.querySelector("input")!.click();
    [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === "Render")!.click();
    expect(document.querySelector(".sb-form-error")?.textContent ?? "").toBe("");
    expect(applied.map((settings) => [settings.timeOutput, settings.rangeStart])).toEqual([["single", initial.rangeStart]]);
  });
});

describe("Render Setup's noise threshold and glare", () => {
  it("applies the Path Tracer's noise threshold and either renderer's glare as typed", () => {
    const applied: { noiseThreshold: number; glare: number; samples: number }[] = [];
    const { extra: _, ...initial } = DEFAULT_RENDER;
    const root = document.body.appendChild(document.createElement("div"));
    dispose = render(() => <RenderSetupDialog initial={{ ...initial, renderer: "path_tracer" }} time={{ start: 0, end: 100 }} viewLabel="Perspective"
      onApply={(settings) => applied.push(settings)} onClose={() => undefined} />, root);
    const field = (label: string) => [...document.querySelectorAll<HTMLLabelElement>("label.sb-field")].find((item) => item.querySelector(".br-label")?.textContent === label)?.querySelector("input");
    const type = (label: string, value: string) => { const input = field(label)!; input.value = value; input.dispatchEvent(new InputEvent("input", { bubbles: true })); };
    expect([field("Noise threshold")?.value, field("Glare (percent)")?.value]).toEqual(["0.02", "0"]);
    type("Noise threshold", "0.03");
    type("Glare (percent)", "25");
    [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === "Render")!.click();
    expect(applied.map((settings) => [settings.noiseThreshold, settings.glare, settings.samples])).toEqual([[0.03, 25, 1024]]);
    type("Glare (percent)", "101");
    [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === "Render")!.click();
    expect(document.querySelector(".sb-form-error")?.textContent).toBe("Glare must be from 0 to 100 percent.");
  });
});
