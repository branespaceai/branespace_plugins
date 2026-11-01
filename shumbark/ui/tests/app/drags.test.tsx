/** Drags that must end with their release, wherever it happens, and leave no trace when the browser cancels them. */
import { createRoot } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { createPlayback } from "../../src/animation/playback";
import { TimeBar } from "../../src/animation/TimeBar";
import { DocumentSession } from "../../src/app/session";
import { CurveWindow } from "../../src/dialogs/CurveWindow";
import { createLoft } from "../../src/document/compound";
import { addNode } from "../../src/document/edits";
import { keyFramesOf } from "../../src/document/keying";
import { nodeFromJson } from "../../src/document/nodeJson";
import { ComputeClient } from "../../src/platform/compute/client";

let disposers: (() => void)[] = [];
const measured = HTMLElement.prototype.getBoundingClientRect;
const capture = { setPointerCapture: Element.prototype.setPointerCapture, releasePointerCapture: Element.prototype.releasePointerCapture, hasPointerCapture: Element.prototype.hasPointerCapture };
/** The element holding the pointer, as a browser keeps it: events go there while it is in the document. */
let captured: Element | undefined;
beforeEach(() => {
  // The time scale is 1,000 pixels wide at the page's left edge: ten pixels a frame over frames 0 to 100.
  HTMLElement.prototype.getBoundingClientRect = function (this: HTMLElement) {
    return this.classList.contains("sb-time-scale") ? ({ left: 0, top: 0, width: 1000, height: 30, right: 1000, bottom: 30, x: 0, y: 0, toJSON: () => ({}) } as DOMRect) : measured.call(this);
  };
  Element.prototype.setPointerCapture = function (this: Element) { captured = this; };
  Element.prototype.releasePointerCapture = function () { captured = undefined; };
  Element.prototype.hasPointerCapture = function (this: Element) { return captured === this; };
});
afterEach(() => {
  for (const dispose of disposers) dispose();
  disposers = [];
  HTMLElement.prototype.getBoundingClientRect = measured;
  Object.assign(Element.prototype, capture);
  captured = undefined;
  document.body.innerHTML = "";
});

/** A pointer event as a browser routes it: to the capturing element while it is in the document, else to `under`. */
function send(type: string, x: number, under: Element, buttons: number, y = 20) {
  const target = captured?.isConnected ? captured : under;
  target.dispatchEvent(new PointerEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, button: type === "pointermove" ? -1 : 0, buttons, pointerId: 1, pointerType: "mouse" }));
  if (type === "pointerup" || type === "pointercancel") captured = undefined;
}

function timeBar() {
  const session = new DocumentSession(new ComputeClient());
  const box = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", animation: { position: [[0, [0, 0, 0]], [30, [10, 0, 0]], [60, [20, 0, 0]]] } });
  session.apply("Setup", (scene) => ({ ...scene, nodes: [box] }), ["n1"]);
  const playback = createRoot((dispose) => { disposers.push(dispose); return createPlayback(session); });
  const root = document.body.appendChild(document.createElement("div"));
  disposers.push(render(() => <TimeBar session={session} playback={playback} onTimeConfig={() => undefined} />, root));
  const markAt = (frame: number) => [...root.querySelectorAll<HTMLElement>(".sb-key-mark")].find((mark) => mark.style.left === `${frame}%`);
  return { session, track: root.querySelector<HTMLElement>(".sb-time-track")!, markAt, keys: () => keyFramesOf(session.stored(), ["n1"]) };
}

describe("dragging a time bar key mark", () => {
  it("ends with the release, wherever the mark it started on has gone", () => {
    const { track, markAt, keys } = timeBar();
    send("pointerdown", 300, markAt(30)!, 1);
    send("pointermove", 400, track, 1);
    expect(keys()).toEqual([0, 40, 60]);
    // Released a few pixels off the new mark, over the track; later the pointer passes the mark with no button held.
    send("pointerup", 404, track, 0);
    send("pointermove", 450, markAt(40)!, 0);
    expect(keys()).toEqual([0, 40, 60]);
  });

  it("leaves the keys where they were when the browser cancels it", () => {
    const { session, track, markAt, keys } = timeBar();
    send("pointerdown", 300, markAt(30)!, 1);
    send("pointermove", 400, track, 1);
    send("pointercancel", 400, track, 0);
    expect(keys()).toEqual([0, 30, 60]);
    expect(session.undoLabel()).toBe("Setup");
  });
});

describe("dragging a loft's deformation point", () => {
  it("leaves the curve as it was when the browser cancels it", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => {
      const shapes = addNode(addNode(scene, nodeFromJson({ id: "n1", kind: "circle", name: "Circle001", color: "#1a9a70" })),
        nodeFromJson({ id: "n2", kind: "rectangle", name: "Rectangle001", color: "#1a9a70" }));
      return createLoft(shapes, "n1", "n2", 0, "copy", {})!.scene;
    });
    const loft = session.scene().nodes.find((node) => node.type === "loft")!;
    const root = document.body.appendChild(document.createElement("div"));
    disposers.push(render(() => <CurveWindow session={session} loft={loft.id} kind="scale" onClose={() => undefined} />, root));
    const svg = root.querySelector("svg.sb-curve-plot")!;
    (svg as unknown as HTMLElement).getBoundingClientRect = () => ({ left: 0, top: 0, width: 320, height: 160, right: 320, bottom: 160, x: 0, y: 0, toJSON: () => ({}) }) as DOMRect;
    send("pointerdown", 308, root.querySelectorAll("circle.sb-curve-point")[1]!, 1, 50);
    send("pointermove", 308, svg, 1, 20);
    send("pointercancel", 308, svg, 0, 20);
    expect(session.undoLabel()).toBe("Setup");
  });
});
