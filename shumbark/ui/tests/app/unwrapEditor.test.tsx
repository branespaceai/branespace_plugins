import { createSignal } from "solid-js";
import { render } from "solid-js/web";
import { afterEach, describe, expect, it } from "vitest";
import { DocumentSession } from "../../src/app/session";
import { drawTemplate, UnwrapEditor } from "../../src/dialogs/UnwrapEditor";
import { addNode, removeNodes } from "../../src/document/edits";
import { stackInput } from "../../src/document/evaluate";
import { nodeFromJson } from "../../src/document/nodeJson";
import type { GeometryNode } from "../../src/document/nodes";
import { setUnwrapUvs } from "../../src/document/stack";
import { ComputeClient } from "../../src/platform/compute/client";
import { flattenMapping } from "../../src/geometry/uv/unwrap";

// jsdom draws nothing; the editor's picking and editing work on the coordinates alone.
HTMLCanvasElement.prototype.getContext = (() => null) as typeof HTMLCanvasElement.prototype.getContext;

let dispose: (() => void) | undefined;
afterEach(() => { dispose?.(); dispose = undefined; document.body.textContent = ""; });

/** Edit UVWs on a box whose six sides Flatten Mapping laid out apart, the editor's view at its first zoom. */
function setup() {
  const session = new DocumentSession(new ComputeClient());
  session.apply("Create Box001", (scene) => addNode(scene, nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70",
    params: { width: 40, length: 20, height: 10 }, modifiers: [{ id: "m1", kind: "unwrap", params: {} }] })), ["n1"]);
  const input = stackInput(session.scene().nodes[0] as GeometryNode, "m1");
  session.apply("Flatten Mapping (Box001)", (scene) => setUnwrapUvs(scene, "n1", "m1", flattenMapping(input), input));
  const [checker, setChecker] = createSignal(false);
  const root = document.body.appendChild(document.createElement("div"));
  dispose = render(() => <UnwrapEditor session={session} nodeId="n1" modifierId="m1" checker={checker()} onChecker={setChecker} onClose={() => undefined} />, root);
  const canvas = root.querySelector("canvas")!;
  const uvs = () => ((session.scene().nodes[0] as GeometryNode).modifiers[0] as { uvs: Float32Array }).uvs;
  // The view holds the 0-1 square 320 pixels wide about its middle (200, 200), v up.
  const screen = (u: number, v: number): [number, number] => [200 + (u - 0.5) * 320, 200 - (v - 0.5) * 320];
  const fire = (type: string, [x, y]: readonly [number, number], keys: { shiftKey?: boolean; ctrlKey?: boolean } = {}) => {
    const event = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y, button: 0, ...keys });
    Object.defineProperty(event, "pointerId", { value: 1 });
    canvas.dispatchEvent(event);
  };
  const drag = (from: readonly [number, number], to: readonly [number, number], keys = {}) => {
    fire("pointerdown", from, keys);
    fire("pointermove", to, keys);
    fire("pointerup", to, keys);
  };
  /** The middle of a face's coordinates. */
  const middle = (face: number): [number, number] => {
    const coords = uvs(), from = input.faceStarts[face]!, to = input.faceStarts[face + 1]!;
    let u = 0, v = 0;
    for (let corner = from; corner < to; corner += 1) { u += coords[corner * 2]! / (to - from); v += coords[corner * 2 + 1]! / (to - from); }
    return [u, v];
  };
  const status = () => root.querySelector(".sb-frame-note")!.textContent;
  return { session, root, fire, drag, screen, middle, status, uvs };
}

describe("Edit UVWs", () => {
  it("add faces with a Shift area drag and take them away with a Ctrl or Cmd one", () => {
    const { fire, drag, screen, middle, status } = setup();
    fire("pointerdown", screen(...middle(0)));
    fire("pointerup", screen(...middle(0)));
    expect(status()).toBe("1 of 6 faces selected");
    // Areas start outside the 0-1 square, where no face lies to be picked. Over nothing, Ctrl takes nothing away.
    drag(screen(-0.3, -0.3), screen(-0.1, -0.1), { ctrlKey: true });
    expect(status()).toBe("1 of 6 faces selected");
    drag(screen(-0.2, -0.2), screen(1.2, 1.2), { shiftKey: true });
    expect(status()).toBe("6 of 6 faces selected");
    drag(screen(-0.2, -0.2), screen(1.2, 1.2), { ctrlKey: true });
    expect(status()).toBe("0 of 6 faces selected");
  });

  it("move a face by a drag as one undo step, and leave the coordinates as they were when a drag is cut off", () => {
    const { session, fire, screen, middle, uvs } = setup();
    const before = uvs(), [u, v] = middle(0);
    const at = screen(u, v);
    fire("pointerdown", at);
    fire("pointermove", [at[0] + 32, at[1]]);
    fire("pointercancel", [at[0] + 32, at[1]]);
    expect([session.undoLabel(), uvs()]).toEqual(["Flatten Mapping (Box001)", before]);
    fire("pointerdown", at);
    fire("pointermove", [at[0] + 16, at[1]]);
    fire("pointermove", [at[0] + 32, at[1]]);
    fire("pointerup", [at[0] + 32, at[1]]);
    // 32 pixels at 320 a unit: a tenth across.
    expect([session.undoLabel(), middle(0)[0] - u]).toEqual(["Move UVWs (Box001)", expect.closeTo(0.1, 5)]);
  });

  it("break the selected edges and unfold the islands, each as one undo step, saying when there is nothing to break", () => {
    const { session, root, status } = setup();
    const button = (label: string) => [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent?.trim() === label)!;
    button("Unfold").click();
    expect(session.undoLabel()).toBe("Unfold UVWs (Box001)");
    button("Edge").click();
    button("Select All").click();
    // Every edge of the flattened box is open already: there is nothing left to cut.
    button("Break Selected").click();
    expect([session.undoLabel(), status()]).toEqual(["Unfold UVWs (Box001)", expect.stringMatching(/^Break parts the faces/)]);
    button("Stitch Selected").click();
    button("Select All").click();
    button("Break Selected").click();
    expect(session.undoLabel()).toBe("Break UVWs (Box001)");
  });

  it("say the modifier is gone and offer no Reset once its object is deleted", () => {
    const { session, root } = setup();
    session.apply("Delete Box001", (scene) => removeNodes(scene, new Set(["n1"])), []);
    const reset = [...root.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent?.trim() === "Reset UVWs")!;
    expect([root.querySelector(".sb-panel-note")?.textContent, reset.disabled]).toEqual(["The Unwrap UVW modifier is gone.", true]);
  });

  it("pin and unpin the selection as undo steps, show the stretch, and save the 0-1 square as a picture", () => {
    const { session, root, fire, screen, middle, status } = setup();
    const button = (label: string, within: ParentNode = root) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((item) => item.textContent?.trim() === label)!;
    expect(button("Pin Selected").disabled).toBe(true);
    fire("pointerdown", screen(...middle(0)));
    fire("pointerup", screen(...middle(0)));
    button("Pin Selected").click();
    // The face is an island of its own: its four vertices are pinned.
    expect([session.undoLabel(), status()]).toEqual(["Pin UVWs (Box001)", "1 of 6 faces selected, 4 pinned"]);
    button("Pin Selected").click();
    expect([session.undoLabel(), status()]).toEqual(["Pin UVWs (Box001)", "The selected vertices are pinned already."]);
    button("Unpin Selected").click();
    expect([session.undoLabel(), status()]).toEqual(["Unpin UVWs (Box001)", "1 of 6 faces selected"]);
    button("Stretch").click();
    expect(root.querySelector(".sb-stretch-legend")?.textContent).toBe("EvenTwice over");
    const exports: [string, string][] = [];
    session.exportFile = async (name: string, mediaType: string) => { exports.push([name, mediaType]); };
    button("Save Template…").click();
    button("Save…", document).click();
    expect(exports).toEqual([[`${session.exportName("")}_Box001_uvw.png`, "image/png"]]);
  });

  it("draw the template with v up, each edge once, the seams twice as thick and the faces filled as asked", () => {
    const plane = stackInput(nodeFromJson({ id: "n2", kind: "plane", name: "Plane001", color: "#1a9a70",
      params: { length: 40, width: 40, length_segments: 4, width_segments: 4 }, modifiers: [{ id: "m1", kind: "unwrap", params: {} }] }) as GeometryNode, "m1");
    const strokes: { width: number; style: string; points: number[] }[] = [], fills: string[] = [], calls: string[] = [];
    let path: number[] = [];
    const context = {
      fillStyle: "", strokeStyle: "", lineWidth: 1,
      clearRect: () => { calls.push("clear"); }, fillRect: () => { calls.push("fill"); },
      beginPath: () => { path = []; }, moveTo: (x: number, y: number) => { path.push(x, y); }, lineTo: (x: number, y: number) => { path.push(x, y); }, closePath: () => undefined,
      fill: () => { fills.push(context.fillStyle); }, stroke: () => { strokes.push({ width: context.lineWidth, style: context.strokeStyle, points: path }); },
    };
    drawTemplate(context as unknown as Parameters<typeof drawTemplate>[0], plane, plane.uvs!, { width: 200, height: 100, fill: "stretch", lines: "black", background: "transparent" });
    // 24 shared edges and 16 open ones round the border; (0, 0) at the bottom left, (1, 1) at the top right.
    expect(strokes.map((stroke) => [stroke.width, stroke.style, stroke.points.length / 4])).toEqual([[1, "#000000", 24], [2, "#000000", 16]]);
    const seam = strokes[1]!.points;
    const has = (x: number, y: number) => seam.some((_, at) => at % 2 === 0 && Math.abs(seam[at]! - x) < 1e-3 && Math.abs(seam[at + 1]! - y) < 1e-3);
    expect([has(0, 100), has(200, 0), calls, new Set(fills)]).toEqual([true, true, ["clear"], new Set(["hsla(240, 85%, 50%, 0.85)"])]);
  });
});
