import { createRoot } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { createPlayback } from "../../src/animation/playback";
import { frameFileName } from "../../src/animation/sequence";
import { rulerStep, TimeBar } from "../../src/animation/TimeBar";
import { TimeConfigDialog } from "../../src/animation/TimeConfigDialog";
import { crc32, zipStored } from "../../src/animation/zip";
import { ComputeClient } from "../../src/platform/compute/client";
import { RenderSetupDialog } from "../../src/dialogs/RenderDialogs";
import { DEFAULT_TIME, type TimeSettings } from "../../src/document/animation";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DEFAULT_RENDER, renderFrames, type RenderSettings } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";

let disposers: (() => void)[] = [];
afterEach(() => { for (const dispose of disposers) dispose(); disposers = []; document.body.innerHTML = ""; });
const mount = (make: () => ReturnType<typeof TimeBar>) => {
  const root = document.createElement("div");
  document.body.append(root);
  disposers.push(render(make, root));
};
const button = (label: string) => [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label || item.getAttribute("aria-label") === label)!;
const field = (label: string) => [...document.querySelectorAll<HTMLLabelElement>("label.sb-field")].find((item) => item.querySelector(".br-label")?.textContent === label)!.querySelector("input")!;
const radio = (label: string) => [...document.querySelectorAll<HTMLLabelElement>("label.sb-check")].find((item) => item.textContent === label)!.querySelector("input")!;
const type = (input: HTMLInputElement, value: string) => { input.value = value; input.dispatchEvent(new InputEvent("input", { bubbles: true })); };
const animated = () => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", animation: { position: [[0, [0, 0, 0]], [30, [10, 0, 0]], [60, [20, 0, 0]]] } });
const sessionWithKeys = () => {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Setup", (scene) => ({ ...scene, nodes: [animated()] }), ["n1"]);
  return session;
};

describe("ZIP archives of frames", () => {
  it("store each file with its CRC-32 and a central directory a reader can follow", async () => {
    expect(crc32(new TextEncoder().encode("123456789"))).toBe(0xcbf43926);
    const zip = await zipStored([{ name: "a_0000.png", data: new Blob(["first"]) }, { name: "a_0001.png", data: new Blob(["second!"]) }]);
    const bytes = new Uint8Array(await zip.arrayBuffer());
    const view = new DataView(bytes.buffer);
    const end = bytes.length - 22;
    expect([view.getUint32(end, true), view.getUint16(end + 10, true)]).toEqual([0x06054b50, 2]);
    const directory = view.getUint32(end + 16, true);
    expect(view.getUint32(directory, true)).toBe(0x02014b50);
    const second = view.getUint32(directory + 46 + 10 + 42, true);
    expect([view.getUint32(second, true), new TextDecoder().decode(bytes.subarray(second + 30, second + 40))]).toEqual([0x04034b50, "a_0001.png"]);
    expect(new TextDecoder().decode(bytes.subarray(second + 40, second + 47))).toBe("second!");
    expect(view.getUint32(second + 14, true)).toBe(crc32(new TextEncoder().encode("second!")));
  });

  it("name frames by scene and frame, and render the frames Render Setup asks for", () => {
    expect([frameFileName("Lamp", 7), frameFileName("Lamp", 12345), frameFileName("Lamp", -3)]).toEqual(["Lamp_0007.png", "Lamp_12345.png", "Lamp_-0003.png"]);
    const render = (settings: Partial<RenderSettings>) => renderFrames({ ...DEFAULT_RENDER, ...settings }, DEFAULT_TIME, 42);
    expect(render({})).toEqual([42]);
    expect(render({ timeOutput: "segment", everyNth: 25 })).toEqual([0, 25, 50, 75, 100]);
    expect(render({ timeOutput: "range", rangeStart: 10, rangeEnd: 13 })).toEqual([10, 11, 12, 13]);
  });
});

describe("the time bar", () => {
  it("shows the frame and the selection's keys, toggles Auto Key and goes to a typed frame", () => {
    const session = sessionWithKeys();
    const playback = createRoot((dispose) => { disposers.push(dispose); return createPlayback(session); });
    mount(() => <TimeBar session={session} playback={playback} onTimeConfig={() => undefined} />);
    const thumb = () => document.querySelector(".sb-time-thumb")!.textContent;
    expect([thumb(), [...document.querySelectorAll<HTMLElement>(".sb-key-mark")].map((mark) => mark.style.left)]).toEqual(["0 / 100", ["0%", "30%", "60%"]]);
    button("Auto Key").click();
    expect([session.autoKey(), document.querySelector(".sb-timebar")!.hasAttribute("data-auto-key")]).toEqual([true, true]);
    const frame = document.querySelector<HTMLInputElement>(".sb-frame-field")!;
    frame.value = "45";
    frame.dispatchEvent(new Event("change", { bubbles: true }));
    expect(thumb()).toBe("45 / 100");
    button("Go to End").click();
    expect(session.frame()).toBe(100);
    document.querySelector<HTMLElement>(".sb-time-track")!.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true }));
    expect(session.frame()).toBe(99);
    expect(rulerStep(100)).toBe(10);
    expect(rulerStep(37)).toBe(5);
  });

  it("names a key mark in a tooltip on hover and still opens its menu on a right-click", () => {
    const session = sessionWithKeys();
    const playback = createRoot((dispose) => { disposers.push(dispose); return createPlayback(session); });
    mount(() => <TimeBar session={session} playback={playback} onTimeConfig={() => undefined} />);
    const mark = document.querySelectorAll<HTMLElement>(".sb-key-mark")[1]!;
    mark.dispatchEvent(new PointerEvent("pointerenter", { pointerType: "mouse" }));
    expect([document.querySelector('[role="tooltip"]')?.textContent, mark.hasAttribute("title")]).toEqual(["Keys at frame 30: drag to move them, right-click for more", false]);
    mark.dispatchEvent(new MouseEvent("contextmenu", { bubbles: true, cancelable: true, button: 2, clientX: 10, clientY: 10 }));
    expect([...document.querySelectorAll('[role="menuitem"]')].map((item) => item.textContent)).toContain("Delete Keys");
  });

  it("steps to the selection's keys and leaves frames that are not keyed alone", () => {
    const session = sessionWithKeys();
    const playback = createRoot((dispose) => { disposers.push(dispose); return createPlayback(session); });
    expect([playback.nextKey(), session.frame()]).toEqual([true, 30]);
    expect([playback.nextKey(), session.frame(), playback.nextKey(), session.frame()]).toEqual([true, 60, false, 60]);
    playback.previousKey();
    playback.previousFrame();
    expect(session.frame()).toBe(29);
    playback.goToStart();
    playback.previousFrame();
    expect(session.frame()).toBe(0);
  });
});

describe("time and output dialogs", () => {
  it("apply a frame rate and an active time segment, and refuse a segment that ends before it starts", () => {
    const applied: Omit<TimeSettings, "extra">[] = [];
    mount(() => <TimeConfigDialog initial={DEFAULT_TIME} onApply={(time) => applied.push(time)} onClose={() => undefined} />);
    expect(radio("NTSC").checked).toBe(true);
    radio("PAL").click();
    type(field("End time (frame)"), "-5");
    button("Apply").click();
    expect([applied.length, document.querySelector(".sb-form-error")?.textContent]).toEqual([0, "The animation must end on a whole frame after the one it starts on."]);
    type(field("End time (frame)"), "250");
    button("Apply").click();
    radio("Custom").click();
    type(field("Frames per second"), "12.5");
    button("Apply").click();
    expect(applied).toEqual([{ fps: 25, start: 0, end: 250 }, { fps: 12.5, start: 0, end: 250 }]);
  });

  it("render a range every Nth frame, refusing a range that runs backwards", () => {
    const applied: Omit<RenderSettings, "extra">[] = [];
    const { extra: _, ...initial } = DEFAULT_RENDER;
    mount(() => <RenderSetupDialog initial={initial} time={{ start: 0, end: 100 }} viewLabel="Perspective" onApply={(settings) => applied.push(settings)} onClose={() => undefined} />);
    expect(radio("Active time segment (0 to 100)").checked).toBe(false);
    radio("Range").click();
    type(field("From frame"), "20");
    type(field("To frame"), "10");
    button("Apply").click();
    expect([applied.length, document.querySelector(".sb-form-error")?.textContent]).toEqual([0, "The range must run from a whole frame to the same or a later one."]);
    type(field("To frame"), "40");
    type(field("Every Nth frame"), "5");
    button("Apply").click();
    expect(applied[0]).toMatchObject({ timeOutput: "range", rangeStart: 20, rangeEnd: 40, everyNth: 5 });
  });
});
