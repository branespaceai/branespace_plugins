// @vitest-environment node
import { describe, expect, it } from "vitest";
import { cloneNodes, setFlag } from "../../src/document/edits";
import { type PrimitiveNode, type Vec3 } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { rotationDegrees, rotationQuaternion } from "../../src/document/transforms";
import { rotateNodes, scaleNodes } from "../../src/hierarchy/moves";

const box = (id: string, position: Vec3 = [0, 0, 0], extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "box", name: `Box${id.slice(1).padStart(3, "0")}`, color: "#1a9a70", transform: { position }, ...extra }) as PrimitiveNode;
const sceneOf = (...nodes: Scene["nodes"]): Scene => ({ ...newScene(), nodes });
const transform = (scene: Scene, id: string) => (scene.nodes.find((node) => node.id === id) as PrimitiveNode).transform;

describe("object transforms", () => {
  it("turn about each pivot or about a shared centre", () => {
    const scene = sceneOf(box("n1", [10, 0, 0]), box("n2", [-10, 0, 0]));
    const own = rotateNodes(scene, ["n1"], [0, 0, 1], 90);
    expect(transform(own, "n1")).toEqual({ position: [10, 0, 0], rotation: [0, 0, 90], scale: [1, 1, 1] });
    const shared = rotateNodes(scene, ["n1", "n2"], [0, 0, 1], 90, [0, 0, 0]);
    expect([transform(shared, "n1").position, transform(shared, "n2").position]).toEqual([[0, 10, 0], [0, -10, 0]]);
    expect(rotateNodes(scene, ["n1"], [0, 0, 1], 0)).toBe(scene);
  });

  it("apply a turn after the object's own rotation, in world axes", () => {
    const tilted = sceneOf({ ...box("n1"), transform: { position: [0, 0, 0], rotation: [90, 0, 0], scale: [1, 1, 1] } });
    expect(transform(rotateNodes(tilted, ["n1"], [0, 0, 1], 90), "n1").rotation).toEqual([90, 0, 90]);
    expect(rotationDegrees(rotationQuaternion([30, 40, 50]))).toEqual([30, 40, 50]);
  });

  it("scale uniformly, keep mirrored axes mirrored and stay inside the file's limits", () => {
    const scene = sceneOf({ ...box("n1", [10, 0, 0]), transform: { position: [10, 0, 0], rotation: [0, 0, 0], scale: [-1, 1, 2] } });
    expect(transform(scaleNodes(scene, ["n1"], 2, [0, 0, 0]), "n1")).toEqual({ position: [20, 0, 0], rotation: [0, 0, 0], scale: [-2, 2, 4] });
    expect(transform(scaleNodes(scene, ["n1"], 2), "n1").position).toEqual([10, 0, 0]);
    expect(transform(scaleNodes(scene, ["n1"], 1e9), "n1").scale).toEqual([-1e6, 1e6, 1e6]);
    expect(transform(scaleNodes(scene, ["n1"], 1e-9), "n1").scale).toEqual([-1e-6, 1e-6, 1e-6]);
    expect([scaleNodes(scene, ["n1"], 1), scaleNodes(scene, ["n1"], -2)]).toEqual([scene, scene]);
  });

  it("clone with fresh ids and the next free names, sharing the parameters", () => {
    const scene = sceneOf(box("n1"), box("n4"), nodeFromJson({ id: "n5", kind: "scatter", name: "Scatter" }), box("n6", [0, 0, 0], { name: "Desk" }));
    const { scene: cloned, ids } = cloneNodes(scene, ["n1", "n5", "n6"]);
    expect(ids).toEqual(["n7", "n8"]);
    expect(cloned.nodes.slice(4).map((node) => [node.id, node.name])).toEqual([["n7", "Box005"], ["n8", "Desk001"]]);
    expect((cloned.nodes[4] as PrimitiveNode).params).toBe((scene.nodes[0] as PrimitiveNode).params);
    expect(cloneNodes(scene, ["n5"]).scene).toBe(scene);
  });

  it("hide and freeze only what changes", () => {
    const scene = sceneOf(box("n1"), box("n2", [0, 0, 0], { hidden: true }));
    expect(setFlag(scene, ["n2"], "hidden", true)).toBe(scene);
    expect(setFlag(scene, ["n1", "n2"], "frozen", true).nodes.map((node) => (node as PrimitiveNode).frozen)).toEqual([true, true]);
  });
});
