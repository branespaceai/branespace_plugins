// @vitest-environment node
import { Matrix4, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { sceneAt } from "../../src/document/animation";
import { type ObjectNode, type SceneNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { alignNodes, arrayNodes, arrayTotal, mirrorNodes, snapshotFrames, snapshotNodes, spaceNodes, type ArraySpec } from "../../src/hierarchy/arrange";
import { worldMatrix } from "../../src/hierarchy/links";
import { sceneBounds } from "../../src/viewports/extents";

const box = (id: string, position: [number, number, number] = [0, 0, 0], extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "box", name: `Box${id.slice(1).padStart(3, "0")}`, color: "#1a9a70", transform: { position }, ...extra });
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const at = (scene: Scene, id: string) => new Vector3().setFromMatrixPosition(worldMatrix(scene, id)).toArray().map((value) => Math.round(value * 1e6) / 1e6 || 0);
const xAxis = (matrix: Matrix4) => { const x = new Vector3(); matrix.extractBasis(x, new Vector3(), new Vector3()); return x.normalize().toArray().map((value) => Math.round(value * 1e6) / 1e6 || 0); };
const flat: ArraySpec = { move: [0, 0, 0], rotate: [0, 0, 0], scale: [100, 100, 100], counts: [1, 1, 1], rows: [[0, 0, 0], [0, 0, 0]] };

describe("the Tools menu's edits", () => {
  it("mirror through the transform centre, the original or a clone of it, keys and all", () => {
    const scene = sceneOf(box("n1", [10, 0, 0], { animation: { position: [[0, [10, 0, 0]], [10, [10, 20, 0]]] } }));
    const mirrored = mirrorNodes(scene, ["n1"], "x", [0, 0, 0], 5);
    expect([at(mirrored.scene, "n1"), worldMatrix(mirrored.scene, "n1").determinant() < 0]).toEqual([[-5, 0, 0], true]);
    expect(at(sceneAt(mirrored.scene, 10), "n1")).toEqual([-5, 20, 0]);
    const copied = mirrorNodes(scene, ["n1"], "xy", [0, 0, 0], 0, "instance");
    expect([copied.ids, at(copied.scene, "n1"), at(copied.scene, "n2"), (copied.scene.nodes[1] as ObjectNode & { instance?: unknown }).instance]).toEqual([["n2"], [10, 0, 0], [-10, 0, 0], { group: "n1" }]);
  });

  it("array copies in one, two and three dimensions, each stepped from the one before about the centre", () => {
    const scene = sceneOf(box("n1", [10, 0, 0]));
    const grid = { ...flat, move: [20, 0, 0], counts: [3, 2, 1], rows: [[0, 30, 0], [0, 0, 0]] } as const satisfies ArraySpec;
    const made = arrayNodes(scene, ["n1"], grid, [10, 0, 0], "copy");
    expect([arrayTotal(grid), made.ids.length]).toEqual([6, 5]);
    expect(made.ids.map((id) => at(made.scene, id))).toEqual([[30, 0, 0], [50, 0, 0], [10, 30, 0], [30, 30, 0], [50, 30, 0]]);
    const ring = arrayNodes(scene, ["n1"], { ...flat, rotate: [0, 0, 90], counts: [4, 1, 1] }, [0, 0, 0], "instance");
    expect(ring.ids.map((id) => at(ring.scene, id))).toEqual([[0, 10, 0], [-10, 0, 0], [0, -10, 0]]);
  });

  it("align an object with a target by bounds or pivots, axis by axis, and take its turn", () => {
    const measure = (scene: Scene, id: string) => sceneBounds(scene, new Set([id]));
    const scene = sceneOf(box("n1"), box("n2", [100, 40, 0], { transform: { position: [100, 40, 0], rotation: [0, 0, 30] } }));
    const lined = alignNodes(scene, ["n1"], "n2", { position: [true, false, false], current: "min", target: "max", orientation: [false, false, false], scale: [false, false, false] }, measure);
    // The default box is 50 wide round its pivot; the turned target reaches beyond its own 25.
    const reach = sceneBounds(scene, new Set(["n2"]))!.max[0];
    expect(at(lined, "n1")).toEqual([reach + 25, 0, 0].map((value) => Math.round(value * 1e6) / 1e6));
    const turned = alignNodes(scene, ["n1"], "n2", { position: [true, true, true], current: "pivot", target: "pivot", orientation: [true, true, true], scale: [false, false, false] }, measure);
    expect([at(turned, "n1"), xAxis(worldMatrix(turned, "n1"))]).toEqual([[100, 40, 0], [0.866025, 0.5, 0]]);
    // Match Scale takes the scale the target shows, here doubled by its parent.
    const parent = nodeFromJson({ id: "n3", kind: "dummy", name: "Dummy001", transform: { scale: [2, 2, 2] } });
    const scaled = sceneOf(box("n1"), box("n2", [10, 0, 0], { parent: "n3" }), parent);
    const matched = alignNodes(scaled, ["n1"], "n2", { position: [false, false, false], current: "pivot", target: "pivot", orientation: [false, false, false], scale: [true, true, true] }, measure);
    expect((matched.nodes[0] as ObjectNode).transform.scale).toEqual([2, 2, 2]);
  });

  it("snapshot still copies where an object stood at frames, and space copies evenly along a path", () => {
    const moving = sceneOf(box("n1", [0, 0, 0], { animation: { position: [[0, [0, 0, 0]], [100, [100, 0, 0]]] } }));
    const frames = snapshotFrames(0, 100, 3);
    const shots = snapshotNodes(moving, ["n1"], frames, "copy");
    expect([frames, shots.ids.map((id) => at(shots.scene, id)), shots.scene.nodes.slice(1).map((node) => (node as ObjectNode).animation)]).toEqual([
      [0, 50, 100], [[0, 0, 0], [50, 0, 0], [100, 0, 0]], [undefined, undefined, undefined],
    ]);
    expect(snapshotNodes(moving, ["n1"], [50], "mesh").scene.nodes[1]!.type).toBe("mesh");
    const path = nodeFromJson({ id: "n2", kind: "editable_spline", name: "Line001", color: "#e5a50a", splines: [{ closed: false, knots: [["corner", [0, 0, 0]], ["corner", [0, 100, 0]]] }] });
    const spaced = spaceNodes(sceneOf(box("n1", [5, 5, 5]), path), ["n1"], "n2", 3, true, "copy");
    expect(spaced.ids.map((id) => at(spaced.scene, id))).toEqual([[0, 0, 0], [0, 50, 0], [0, 100, 0]]);
    expect(xAxis(worldMatrix(spaced.scene, spaced.ids[1]!))).toEqual([0, 1, 0]);
  });
});
