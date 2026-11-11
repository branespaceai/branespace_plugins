import { createRoot } from "solid-js";
import { Vector2 } from "three";
import { afterEach, describe, expect, it } from "vitest";
import { createEditing } from "../../src/app/editing";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { nodeFromJson } from "../../src/document/nodeJson";
import type { GeometryNode } from "../../src/document/nodes";
import { addModifier } from "../../src/document/stack";
import { DocumentSession } from "../../src/app/session";
import type { ViewportPointer } from "../../src/interaction/tools";
import { viewCamera } from "../../src/viewports/camera";
import { homeDisplay, homeView } from "../../src/viewports/views";

const setup = () => {
  const session = new DocumentSession(new ComputeClient());
  const nodes = [["n1", false], ["n2", false], ["n3", true]] as const;
  session.apply("Setup", (scene) => nodes.reduce((current, [id, hidden]) =>
    addNode(current, nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70", hidden })), scene));
  const prompts: string[] = [];
  // Effects start once the root is made, so the tests act outside it.
  const editing = createRoot((dispose) => { disposers.push(dispose); return createEditing(session, (text) => prompts.push(text)); });
  return { session, prompts, editing };
};
let disposers: (() => void)[] = [];
afterEach(() => { for (const dispose of disposers) dispose(); disposers = []; });
const top = homeView("top", { spacing: 10, majorEvery: 10 });
const at = (x: number, y: number): ViewportPointer => ({
  slot: 0, state: top, display: homeDisplay("top"), camera: viewCamera(top, 1, 1000).camera,
  size: new Vector2(200, 200), point: new Vector2(x, y), add: false, subtract: false, clone: false,
});

describe("editing commands", () => {
  it("start each stack at its top again for a new or opened document, whose objects get the same ids", () => {
    const { session, editing } = setup();
    session.apply("Stack", (scene) => addModifier(addModifier(scene, "n1", "bend", 0).scene, "n1", "taper", 1).scene);
    const node = () => session.scene().nodes[0] as GeometryNode;
    const [bend, taper] = node().modifiers.map((entry) => entry.id);
    editing.stack.choose(node(), bend!);
    expect(editing.stack.current(node())).toBe(bend);
    editing.stack.reset();
    expect(editing.stack.current(node())).toBe(taper);
  });

  it("name deletions after what they delete and bring the selection back on undo", () => {
    const { session, editing } = setup();
    session.select(["n1"]);
    editing.deleteSelection();
    expect([session.undoLabel(), session.scene().nodes.length]).toEqual(["Delete Box n1", 2]);
    session.undo();
    editing.selectAll();
    expect(session.selection()).toEqual(["n1", "n2"]);
    editing.deleteSelection();
    expect(session.undoLabel()).toBe("Delete 2 Objects");
    session.undo();
    expect(session.selection()).toEqual(["n1", "n2"]);
  });

  it("let Delete and tool changes only drop a creation that is in progress", () => {
    const { session, editing, prompts } = setup();
    session.select(["n1"]);
    editing.choose({ kind: "create", object: "sphere" });
    expect(prompts.at(-1)).toBe("Drag in a viewport to create a Sphere.");
    editing.pointerTool().down(at(100, 100));
    editing.pointerTool().move(at(120, 100));
    expect(session.scene().nodes.length).toBe(4);
    editing.deleteSelection();
    expect([session.scene().nodes.length, session.selection()]).toEqual([3, ["n1"]]);
    editing.pointerTool().down(at(100, 100));
    editing.pointerTool().move(at(120, 100));
    editing.choose({ kind: "select" });
    expect([session.scene().nodes.length, editing.creating(), prompts.at(-1)]).toEqual([3, undefined, "Click or drag to select objects."]);
  });

  it("invert within what can be selected and switch grid snap", () => {
    const { session, editing, prompts } = setup();
    session.select(["n1"]);
    editing.selectInvert();
    expect(session.selection()).toEqual(["n2"]);
    editing.toggleSnap();
    expect([editing.snapping(), prompts.at(-1)]).toEqual([true, "Snap to grid points is on."]);
  });

  it("hide, freeze and clone the selection as named steps", () => {
    const { session, editing } = setup();
    const flags = () => session.scene().nodes.map((node) => node.type === "primitive" ? [node.hidden, node.frozen] : []);
    session.select(["n1"]);
    editing.hideSelection();
    expect([flags(), session.selection(), session.undoLabel()]).toEqual([[[true, false], [false, false], [true, false]], [], "Hide Box n1"]);
    editing.unhideAll();
    expect([flags().every(([hidden]) => !hidden), session.undoLabel()]).toEqual([true, "Unhide All"]);
    session.select(["n2"]);
    editing.hideUnselected();
    expect(flags().map(([hidden]) => hidden)).toEqual([true, false, true]);
    editing.freezeSelection();
    expect([flags()[1], session.selection(), session.undoLabel()]).toEqual([[false, true], [], "Freeze Box n2"]);
    editing.unfreezeAll();
    editing.unhideAll();
    session.select(["n1", "n2"]);
    editing.cloneSelection();
    expect([session.scene().nodes.length, session.selection(), session.undoLabel()]).toEqual([5, ["n4", "n5"], "Clone 2 Objects"]);
  });

  it("convert to an editable mesh and edit its sub-objects, leaving sub-objects when the selection or tool changes", () => {
    const { session, editing, prompts } = setup();
    session.select(["n1"]);
    // A level key on a parametric object turns it into an editable mesh first, as one undo step.
    editing.subs.toggleLevel("vertex");
    expect(prompts.at(-1)).toMatch(/^Converted Box n1 to an editable mesh to edit its vertex sub-objects/);
    expect([session.scene().nodes[0]!.type, session.undoLabel(), editing.subs.level()]).toEqual(["mesh", "Convert Box n1 to Editable Mesh", "vertex"]);
    session.undo();
    // A particle system stays as it is: its particles come and go with the frames.
    session.apply("Spray", (scene) => addNode(scene, nodeFromJson({ id: "n9", kind: "spray", name: "Spray001", color: "#1a9a70" })));
    session.select(["n9"]);
    editing.subs.toggleLevel("vertex");
    expect([session.scene().nodes.at(-1)!.type, editing.subs.level(), prompts.at(-1)]).toEqual(["particles", undefined, expect.stringMatching(/^A particle system has no parts/)]);
    session.undo();
    session.select(["n1"]);
    editing.convertToMesh();
    expect([session.scene().nodes[0]!.type, session.undoLabel()]).toEqual(["mesh", "Convert Box n1 to Editable Mesh"]);
    editing.subs.toggleLevel("vertex");
    editing.selectAll();
    expect(editing.subs.context()?.items.size).toBe(8);
    editing.selectInvert();
    expect(editing.subs.context()?.items.size).toBe(0);
    editing.subs.toggleLevel("polygon");
    const mesh = () => (session.scene().nodes[0] as import("../../src/document/nodes").MeshNode).mesh;
    const faces = () => mesh().faceStarts.length - 1;
    editing.subs.context()!.select([0]);
    editing.deleteSelection();
    expect([faces(), session.undoLabel(), editing.subs.context()?.items.size]).toEqual([5, "Delete Polygon", 0]);
    session.undo();
    editing.subs.context()!.select([0, 1]);
    editing.subs.detach();
    expect([faces(), session.scene().nodes.at(-1)!.name, session.undoLabel()]).toEqual([4, "Object001", "Detach 2 Polygons"]);
    session.undo();
    editing.subs.context()!.select([0]);
    editing.subs.collapse();
    expect([faces(), mesh().positions.length / 3]).toEqual([5, 5]);
    session.select(["n2"]);
    expect(editing.subs.context()).toBeUndefined();
    session.select(["n1"]);
    editing.subs.toggleLevel("edge");
    editing.choose({ kind: "create", object: "box" });
    expect(editing.subs.level()).toBeUndefined();
  });

  it("make a boolean with Pick Operand B, taking B away with Move, and refuse the object itself", () => {
    const { session, editing, prompts } = setup();
    editing.booleans.pickOperand();
    expect(prompts.at(-1)).toMatch(/operand A\) first/);
    session.select(["n1"]);
    editing.booleans.pickOperand();
    const tool = editing.mainTool();
    if (tool.kind !== "pick") throw new Error("Pick Operand B should wait for a click.");
    expect(editing.booleans.picking()).toBe(true);
    expect(tool.request.take("n1").done).toBe(false);
    expect(tool.request.take("n2").done).toBe(true);
    expect([session.undoLabel(), session.scene().nodes.map((node) => `${node.id}:${node.type}`)]).toEqual(["Boolean Box n1 and Box n2", ["n1:boolean", "n3:primitive"]]);
    session.undo();
    expect(session.scene().nodes.length).toBe(3);
  });

  it("place a Text shape with one click and stay ready for another", () => {
    const { session, editing } = setup();
    editing.choose({ kind: "create", object: "text" });
    editing.pointerTool().down(at(100, 100));
    editing.pointerTool().up(at(100, 100));
    const made = session.scene().nodes.at(-1)!;
    expect([made.type, made.name, session.selection(), editing.mainTool()]).toEqual(["shape", "Text001", [made.id], { kind: "create", object: "text" }]);
  });
});
