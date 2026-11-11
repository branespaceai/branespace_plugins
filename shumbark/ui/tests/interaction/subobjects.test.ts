// @vitest-environment node
import { Matrix4, Vector2 } from "three";
import { createSpecs, createStackEntries } from "../../src/app/editing";
import { createLatticeEditing } from "../../src/app/lattice";
import { evaluateNode } from "../../src/document/evaluate";
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { collapseNodes } from "../../src/document/editmesh";
import { type GeometryNode, type MeshNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { edgeKey, type SubLevel } from "../../src/geometry/mesh/editing";
import { defaults } from "../../src/geometry/objects/params";
import { createSubObjects } from "../../src/app/subobjects";
import { pickSubObjects, regionSubObjects } from "../../src/interaction/subobjects";
import { selectTool, transformTool, type Constraint, type SubContext, type ToolContext, type ViewportPointer } from "../../src/interaction/tools";
import { viewCamera } from "../../src/viewports/camera";
import { SubObjectOverlay } from "../../src/viewports/overlay";
import { homeDisplay, homeView } from "../../src/viewports/views";

const grid = newScene().grid;
const top = homeView("top", grid);
const size = new Vector2(200, 200);
const camera = viewCamera(top, 1, 1000).camera;
/** One scene unit per pixel in the home Top view, the origin at the viewport's centre. */
const at = (x: number, y: number, extra: Partial<ViewportPointer> = {}): ViewportPointer => ({
  slot: 0, state: top, display: homeDisplay("perspective"), camera, size, point: new Vector2(x, y), add: false, subtract: false, clone: false, ...extra,
});
const cubeNode = () => {
  const box = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { length: 20, width: 20, height: 20 } });
  return collapseNodes({ ...newScene(), nodes: [box] }, ["n1"]).nodes[0] as MeshNode;
};
const vertexAt = (node: MeshNode, x: number, y: number, z: number) =>
  Array.from({ length: node.mesh.positions.length / 3 }, (_, index) => index).find((index) => [0, 1, 2].every((axis) => node.mesh.positions[index * 3 + axis] === [x, y, z][axis]))!;
const topFace = (node: MeshNode) => Array.from({ length: node.mesh.faceStarts.length - 1 }, (_, face) => face).find((face) =>
  [...node.mesh.faceVertices.subarray(node.mesh.faceStarts[face]!, node.mesh.faceStarts[face + 1]!)].every((vertex) => node.mesh.positions[vertex * 3 + 2] === 20))!;

describe("sub-object picking", () => {
  const node = cubeNode();
  const pick = (level: SubLevel, x: number, y: number) => pickSubObjects(node, level, { camera, size, point: new Vector2(x, y), ortho: true });

  it("prefer the vertex or edge nearer the viewer where two line up", () => {
    expect(pick("vertex", 110, 90)).toEqual([vertexAt(node, 10, 10, 20)]);
    expect(pick("vertex", 100, 100)).toEqual([]);
    expect(pick("edge", 110, 100)).toEqual([edgeKey(vertexAt(node, 10, -10, 20), vertexAt(node, 10, 10, 20))]);
  });

  it("take the polygon under the pointer, or its whole element, and regions of each kind", () => {
    expect(pick("polygon", 100, 100)).toEqual([topFace(node)]);
    expect(pick("element", 100, 100).length).toBe(6);
    expect(regionSubObjects(node, "vertex", camera, size, { x0: 105, y0: 85, x1: 115, y1: 115 }).length).toBe(4);
    expect(regionSubObjects(node, "polygon", camera, size, { x0: 98, y0: 98, x1: 102, y1: 102 })).toEqual([]);
    expect(regionSubObjects(node, "polygon", camera, size, { x0: 105, y0: 95, x1: 115, y1: 105 }).length).toBe(3);
  });
});

describe("sub-object tools", () => {
  const setup = (constraint: Constraint = "xy") => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => addNode(scene, cubeNode()), ["n1"]);
    let items: ReadonlySet<number> = new Set();
    const level: SubLevel = "polygon";
    const sub = (): SubContext => ({ node: session.scene().nodes[0] as MeshNode, matrix: new Matrix4(), level, items, select: (next) => { items = new Set(next); } });
    const context: ToolContext = {
      session, snapping: () => false, angleSnapping: () => false, constraint: () => constraint, grid: () => grid,
      creationParams: (kind) => defaults(createSpecs(kind)), prompt: () => undefined, region: () => undefined, subObject: sub,
    };
    return { session, context, items: () => items, node: () => session.scene().nodes[0] as MeshNode };
  };

  it("select polygons by clicking, adding and taking away", () => {
    const { context, items, node } = setup();
    const tool = selectTool(context);
    const click = (x: number, y: number, extra: Partial<ViewportPointer> = {}) => { tool.down(at(x, y, extra)); tool.up(at(x, y, extra)); };
    click(100, 100);
    expect([...items()]).toEqual([topFace(node())]);
    click(40, 40);
    expect([...items()]).toEqual([]);
  });

  it("move the selected polygon's vertices as one undo step, leaving the object's transform alone", () => {
    const { session, context, node } = setup("z");
    context.subObject!()!.select([topFace(node())]);
    const tool = transformTool(context, "move");
    expect(tool.down(at(100, 100))).toBe(true);
    tool.move(at(100, 80));
    tool.up(at(100, 80));
    const face = topFace(cubeNode());
    const ring = [...node().mesh.faceVertices.subarray(node().mesh.faceStarts[face]!, node().mesh.faceStarts[face + 1]!)];
    expect(ring.map((vertex) => node().mesh.positions[vertex * 3 + 2])).toEqual([40, 40, 40, 40]);
    expect([node().transform.position, session.undoLabel()]).toEqual([[0, 0, 0], "Move Polygon"]);
    session.undo();
    expect(topFace(node())).toBe(face);
  });
});

describe("hovering sub-objects", () => {
  it("names what a click would pick, and the overlay swaps only its highlight as the pointer moves", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (scene) => addNode(scene, cubeNode()), ["n1"]);
    const subs = createSubObjects(session, () => undefined, () => false);
    subs.setLevel("polygon");
    subs.hover(at(100, 100));
    expect([...subs.hovered()]).toEqual([topFace(cubeNode())]);
    const overlay = new SubObjectOverlay();
    expect(overlay.sync(subs.overlay())).toBe(true);
    const shown = [...overlay.root.children];
    expect(shown.length).toBe(2);
    subs.hover(at(100, 101));
    expect(overlay.sync(subs.overlay())).toBe(false);
    subs.hover(at(40, 40));
    expect([subs.hovered().size, overlay.sync(subs.overlay())]).toEqual([0, true]);
    expect(overlay.root.children).toEqual(shown.slice(0, 1));
    subs.hover(at(100, 100));
    subs.setLevel(undefined);
    expect([subs.hovered().size, subs.overlay()]).toEqual([0, undefined]);
  });
});

describe("FFD control points", () => {
  it("pick and move as one undo step that bends the object, and stop when another stack entry is chosen", () => {
    const session = new DocumentSession(new ComputeClient());
    const box = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { length: 20, width: 20, height: 20 }, modifiers: [{ id: "m1", kind: "ffd2" }] });
    session.apply("Setup", (scene) => addNode(scene, box), ["n1"]);
    const stack = createStackEntries(session);
    const lattice = createLatticeEditing(session, stack, () => undefined, () => false);
    expect([lattice.available(), lattice.on()]).toEqual([true, false]);
    lattice.toggle();
    // Eight control points, joined by the twelve edges of the lattice.
    const shown = lattice.overlay();
    expect([lattice.context()?.node.mesh.positions.length, shown && shown.kind !== "spline" ? shown.wires?.length : 0]).toEqual([24, 24]);
    const context: ToolContext = {
      session, snapping: () => false, angleSnapping: () => false, constraint: () => "z", grid: () => grid,
      creationParams: (kind) => defaults(createSpecs(kind)), prompt: () => undefined, region: () => undefined, subObject: () => lattice.context(),
    };
    // In Top the lattice's top corner at +x +y hides the bottom one under it, and is the one picked.
    const select = selectTool(context);
    select.down(at(110, 90));
    select.up(at(110, 90));
    expect([...lattice.context()!.items]).toEqual([7]);
    const move = transformTool(context, "move");
    expect(move.down(at(110, 90))).toBe(true);
    move.move(at(110, 70));
    move.up(at(110, 70));
    const node = () => session.scene().nodes[0] as GeometryNode;
    const positions = evaluateNode(node()).mesh.positions;
    const has = (x: number, y: number, z: number) => Array.from({ length: positions.length / 3 }, (_, index) => index).some((index) =>
      [x, y, z].every((value, axis) => Math.abs(positions[index * 3 + axis]! - value) < 1e-4));
    expect([has(10, 10, 40), has(10, 10, 20), has(-10, -10, 0), session.undoLabel()]).toEqual([true, false, true, "Move Control Point"]);
    stack.choose(node(), "base");
    expect([lattice.context(), lattice.available()]).toEqual([undefined, false]);
  });
});
