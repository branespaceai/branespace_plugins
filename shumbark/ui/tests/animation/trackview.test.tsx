import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { TrackView } from "../../src/animation/TrackView";
import { ComputeClient } from "../../src/platform/compute/client";
import { type ObjectNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { DocumentSession } from "../../src/app/session";
import { trackOf } from "../../src/animation/tracks";

let disposers: (() => void)[] = [];
afterEach(() => { for (const dispose of disposers) dispose(); disposers = []; document.body.innerHTML = ""; });
const box = () => nodeFromJson({
  id: "n1", kind: "box", name: "Box001", color: "#1a9a70",
  animation: { position: [[0, [0, 0, 0]], [30, [30, 10, 0]], [60, [60, 0, 0]]], params: { height: [[0, 10], [60, 70]] } },
});
const setup = () => {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Setup", (scene) => ({ ...scene, nodes: [box()] }), ["n1"]);
  const root = document.createElement("div");
  document.body.append(root);
  disposers.push(render(() => <TrackView session={session} onClose={() => undefined} />, root));
  return session;
};
const position = { node: "n1", kind: "transform", channel: "position" } as const;

describe("Track View's undo and redo", () => {
  it("are the Studio's own, which first drop a creation or a drag under way", () => {
    const session = new DocumentSession(new ComputeClient());
    const calls: string[] = [];
    const root = document.body.appendChild(document.createElement("div"));
    disposers.push(render(() => <TrackView session={session} undo={() => calls.push("undo")} redo={() => calls.push("redo")} onClose={() => undefined} />, root));
    const content = document.querySelector(".sb-track-content")!;
    for (const init of [{ ctrlKey: true }, { ctrlKey: true, shiftKey: true }, { metaKey: true, code: "KeyY" }] as const) {
      content.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, key: "z", code: "KeyZ", ...init }));
    }
    expect(calls).toEqual(["undo", "redo", "redo"]);
  });
});
const stored = (session: DocumentSession) => session.stored().nodes[0] as ObjectNode;
const button = (label: string) => [...document.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent === label)!;
const marks = () => [...document.querySelectorAll<SVGRectElement>(".sb-dope-key")];
const mark = (label: string) => marks().find((item) => item.getAttribute("aria-label") === label)!;
const press = (target: Element, type: string, options: PointerEventInit = {}) =>
  target.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, button: 0, buttons: 1, clientX: 0, clientY: 0, ...options }));
const click = (target: Element, options: PointerEventInit = {}) => {
  press(target, "pointerdown", options);
  press(target.closest("svg")!, "pointerup", options);
};

describe("Track View", () => {
  it("lists the animated objects and their tracks, with each key on the dope sheet", () => {
    setup();
    expect([...document.querySelectorAll(".sb-track-row")].map((row) => row.textContent?.replace(/[▸▾]/g, ""))).toEqual(["Box001", "Position", "Height"]);
    expect(marks().map((item) => item.getAttribute("aria-label"))).toEqual([
      "Box001, key at frame 0", "Box001, key at frame 30", "Box001, key at frame 60",
      "Position, key at frame 0", "Position, key at frame 30", "Position, key at frame 60", "Height, key at frame 0", "Height, key at frame 60",
    ]);
    button("▾").click();
    expect(document.querySelectorAll(".sb-track-row").length).toBe(1);
  });

  it("selects keys and sets their tangents, deletes them, and undoes from its own keys", () => {
    const session = setup();
    click(mark("Position, key at frame 30"));
    expect(mark("Position, key at frame 30").hasAttribute("data-selected")).toBe(true);
    button("Step").click();
    expect(trackOf(stored(session), position)![1]).toMatchObject({ inTangent: "step", outTangent: "step" });
    expect(document.querySelector(".sb-track-status")!.textContent).toBe("Step tangents on 1 key.");
    // An object's mark stands for all its keys at that frame. Pressing it brings the focus into the window,
    // so Delete deletes the keys rather than the selected objects.
    const outside = document.body.appendChild(document.createElement("button"));
    outside.focus();
    click(mark("Box001, key at frame 60"));
    expect(document.activeElement).toBe(document.querySelector(".sb-track-main"));
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, key: "Delete" }));
    expect([trackOf(stored(session), position)!.map((key) => key.frame), trackOf(stored(session), { node: "n1", kind: "param", key: "height" })!.map((key) => key.frame)]).toEqual([[0, 30], [0]]);
    document.querySelector(".sb-track-toolbar")!.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, code: "KeyZ", key: "z", ctrlKey: true }));
    expect(trackOf(stored(session), position)!.map((key) => key.frame)).toEqual([0, 30, 60]);
  });

  it("drags keys along in time, one undo step a drag, and copies them with Shift", () => {
    const session = setup();
    const sheet = document.querySelector(".sb-dope-sheet")!;
    // Without a layout the sheet is 640 pixels for frames -3 to 103.
    const x = (frame: number) => ((frame + 3) / 106) * 640;
    press(mark("Position, key at frame 30"), "pointerdown", { clientX: x(30) });
    press(sheet, "pointermove", { clientX: x(40) });
    press(sheet, "pointerup", { clientX: x(40) });
    expect([trackOf(stored(session), position)!.map((key) => key.frame), session.undoLabel()]).toEqual([[0, 40, 60], "Move Keys"]);
    press(mark("Position, key at frame 40"), "pointerdown", { clientX: x(40), shiftKey: true });
    press(sheet, "pointermove", { clientX: x(50) });
    press(sheet, "pointerup", { clientX: x(50) });
    expect([trackOf(stored(session), position)!.map((key) => key.frame), session.undoLabel()]).toEqual([[0, 40, 50, 60], "Copy Keys"]);
  });

  it("draws function curves of the tracks, and opens Key Info on the selected key", () => {
    const session = setup();
    click(mark("Position, key at frame 30"));
    button("Function Curves").click();
    // Three for the position's coordinates, one for the height.
    expect(document.querySelectorAll(".sb-curve path").length).toBe(4);
    expect(document.querySelectorAll(".sb-curve-key[data-selected]").length).toBe(3);
    expect(document.querySelectorAll(".sb-curve-handles circle").length).toBe(6);
    button("Key Info…").click();
    const info = document.querySelector(".sb-key-info")!;
    expect([info.querySelector(".sb-key-info-track")!.textContent, info.querySelector(".sb-key-info-nav span")!.textContent]).toEqual(["Box001: Position", "Key 2 of 3"]);
    const y = [...info.querySelectorAll<HTMLInputElement>(".sb-spinner-input")][2]!;
    y.focus();
    y.value = "25";
    y.dispatchEvent(new InputEvent("input", { bubbles: true }));
    y.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    expect([trackOf(stored(session), position)![1]!.value, session.undoLabel()]).toEqual([[30, 25, 0], "Key Info: Value"]);
    info.querySelector<HTMLButtonElement>('[aria-label="Next key"]')!.click();
    expect(document.querySelector(".sb-key-info-nav span")!.textContent).toBe("Key 3 of 3");
  });
});
