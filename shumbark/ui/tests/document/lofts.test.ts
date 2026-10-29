import { createRoot } from "solid-js";
import { Vector2 } from "three";
import { afterEach, describe, expect, it } from "vitest";
import { createEditing } from "../../src/app/editing";
import { ComputeClient } from "../../src/platform/compute/client";
import { addLoftShape, createLoft, keepDerived, moveLoftShape, removeLoftShape, setDeformation } from "../../src/document/compound";
import { addNode, setParam } from "../../src/document/edits";
import { type LoftNode, type SceneNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { faceCount } from "../../src/geometry/mesh/polymesh";
import { evaluateNode } from "../../src/document/evaluate";
import type { ViewportPointer } from "../../src/interaction/tools";
import { viewCamera } from "../../src/viewports/camera";
import { homeDisplay, homeView } from "../../src/viewports/views";

const path = () => nodeFromJson({
  id: "n1", kind: "editable_spline", name: "Line001", color: "#e5a50a", transform: { position: [-30, 0, 0] },
  splines: [{ closed: false, knots: [["corner", [0, 0, 0]], ["corner", [0, 40, 0]]] }],
});
const circle = (id: string, radius: number) => nodeFromJson({ id, kind: "circle", name: `Circle${id}`, color: "#3c73c8", params: { radius } });
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const loftOf = (scene: Scene) => scene.nodes.find((node): node is LoftNode => node.type === "loft")!;

describe("lofts", () => {
  it("are made where the path stands, following the shapes with Instance and taking them with Move", () => {
    const scene = sceneOf(path(), circle("n2", 5));
    const made = createLoft(scene, "n1", "n2", 0, "instance")!;
    const loft = loftOf(made.scene);
    expect([made.id, loft.name, loft.transform.position, loft.path.node, loft.sections.map((section) => [section.at, section.node])]).toEqual(["n3", "Loft001", [-30, 0, 0], "n1", [[0, "n2"]]]);
    expect(faceCount(evaluateNode(loft).mesh)).toBeGreaterThan(20);
    expect(createLoft(scene, "n1", "n2", 0, "move")!.scene.nodes.map((node) => node.type)).toEqual(["loft"]);
    expect(loftOf(createLoft(scene, "n1", "n2", 0, "copy")!.scene).sections[0]!.node).toBeUndefined();
    expect(createLoft(sceneOf(path(), nodeFromJson({ id: "n2", kind: "box", name: "Box001", color: "#1a9a70" })), "n1", "n2", 0, "copy")).toBeUndefined();
  });

  it("add, move and take shapes off the path, and switch deformations, all through the file", () => {
    const made = createLoft(sceneOf(path(), circle("n2", 5), circle("n4", 2)), "n1", "n2", 0, "instance")!;
    let scene = addLoftShape(made.scene, made.id, "n4", 100, "copy");
    scene = addLoftShape(scene, made.id, "n4", 100, "instance");
    expect(loftOf(scene).sections.map((section) => [section.at, section.node])).toEqual([[0, "n2"], [100, "n4"]]);
    scene = moveLoftShape(scene, made.id, 1, 60);
    scene = setDeformation(scene, made.id, "twist", { on: true, points: [[0, 0], [100, 90]] });
    const back = sceneFromJson(sceneToJson(scene));
    expect(loftOf(back)).toEqual(loftOf(scene));
    expect(loftOf(removeLoftShape(back, made.id, 0)).sections.map((section) => section.at)).toEqual([60]);
  });

  it("follow their shapes' edits after every edit, and keep their copies once the shapes go", () => {
    const before = createLoft(sceneOf(path(), circle("n2", 5)), "n1", "n2", 0, "instance")!.scene;
    const edited = keepDerived(before, setParam(before, "n2", "radius", 9));
    const knot = loftOf(edited).sections[0]!.shape.splines[0]!.knots[0]!;
    expect(knot.point).toEqual([9, 0, 0]);
    // Nothing changed beside the loft: it stays the same object.
    expect(keepDerived(edited, edited)).toBe(edited);
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", () => before);
    session.apply("Change Radius", (scene) => setParam(scene, "n2", "radius", 7));
    expect(loftOf(session.stored()).sections[0]!.shape.splines[0]!.knots[0]!.point).toEqual([7, 0, 0]);
    session.apply("Delete", (scene) => ({ ...scene, nodes: scene.nodes.filter((node) => node.id !== "n2") }));
    expect(loftOf(session.stored()).sections[0]!.shape.splines[0]!.knots[0]!.point).toEqual([7, 0, 0]);
  });
});

describe("Get Shape", () => {
  let disposers: (() => void)[] = [];
  afterEach(() => { for (const dispose of disposers) dispose(); disposers = []; });
  const top = homeView("top", { spacing: 10, majorEvery: 10 });
  /** In the home Top view a 200-pixel viewport shows one unit per pixel, the origin at its centre. */
  const at = (x: number, y: number): ViewportPointer => ({
    slot: 0, state: top, display: homeDisplay("top"), camera: viewCamera(top, 1, 1000).camera,
    size: new Vector2(200, 200), point: new Vector2(100 + x, 100 - y), add: false, subtract: false, clone: false,
  });

  it("makes a loft of the selected path and the shape clicked, then adds shapes at Path per cent", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => [path(), circle("n2", 5), circle("n4", 2)].reduce(addNode, scene), ["n1"]);
    const prompts: string[] = [];
    const editing = createRoot((dispose) => { disposers.push(dispose); return createEditing(session, (text) => prompts.push(text)); });
    editing.loft.getShape();
    expect(editing.mainTool()).toMatchObject({ kind: "pick", purpose: "get_shape" });
    // The circle of radius 5 at the origin: its wire passes (5, 0).
    editing.pointerTool().down(at(5, 0));
    expect([session.selection(), session.undoLabel(), loftOf(session.stored()).sections.length]).toEqual([["n5"], "Create Loft001", 1]);
    editing.loft.setAt(100);
    editing.pointerTool().down(at(2, 0));
    expect(loftOf(session.stored()).sections.map((section) => [section.at, section.node])).toEqual([[0, "n2"], [100, "n4"]]);
    editing.pointerTool().down(at(60, 60));
    editing.loft.getShape();
    expect(editing.mainTool().kind).toBe("select");
  });
});
