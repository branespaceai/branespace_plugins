// @vitest-environment node
import { Matrix4, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { addNode, setTransform } from "../../src/document/edits";
import { type PrimitiveNode, type SceneNode, type Transform } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, SceneError, type Scene } from "../../src/document/scene";
import { geometryMatrix, inWorld, linkProblem, topLevel, treeOrder, worldMatrix } from "../../src/hierarchy/links";

const box = (id: string, transform: Partial<Transform> = {}, extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "box", name: `Box${id}`, color: "#1a9a70", transform, ...extra }) as PrimitiveNode;
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const at = (matrix: Matrix4) => new Vector3().setFromMatrixPosition(matrix).toArray();
const close = (actual: readonly number[], expected: readonly number[], digits = 6) => actual.forEach((value, index) => expect(value).toBeCloseTo(expected[index]!, digits));

describe("links", () => {
  it("place what hangs from a parent under the parent, and keep unchanged matrices from scene to scene", () => {
    const parent = box("n1", { position: [10, 0, 0], rotation: [0, 0, 90], scale: [2, 2, 2] });
    const child = box("n2", { position: [5, 0, 0] }, { parent: "n1", offset: { position: [1, 0, 0] } });
    const scene = sceneOf(parent, child, box("n3"));
    close(at(worldMatrix(scene, "n2")), [10, 10, 0]);
    // The geometry sits one unit along the child's own X, which its parent turned onto the world's Y and doubled.
    close(at(geometryMatrix(scene, "n2")), [10, 12, 0]);
    const other = setTransform(scene, "n3", { position: [0, 0, 5], rotation: [0, 0, 0], scale: [1, 1, 1] });
    expect(worldMatrix(other, "n2")).toBe(worldMatrix(scene, "n2"));
    const moved = setTransform(scene, "n1", { ...parent.transform, position: [0, 0, 0] });
    expect(worldMatrix(moved, "n2")).not.toBe(worldMatrix(scene, "n2"));
    close(at(worldMatrix(moved, "n2")), [0, 10, 0]);
    expect(inWorld(scene, scene.nodes[2] as PrimitiveNode)).toBe(scene.nodes[2]);
    close(inWorld(scene, child).transform.rotation, [0, 0, 90]);
    expect(inWorld(scene, child).transform.scale).toEqual([2, 2, 2]);
  });

  it("list nodes as they hang, and keep a selected child with its selected parent", () => {
    const scene = sceneOf(box("n3", {}, { parent: "n1" }), box("n1"), box("n2", {}, { parent: "n3" }), box("n4"));
    expect(treeOrder(scene).map(({ node, depth }) => [node.id, depth])).toEqual([["n1", 0], ["n3", 1], ["n2", 2], ["n4", 0]]);
    expect(topLevel(scene, ["n2", "n1", "n4"])).toEqual(["n1", "n4"]);
  });

  it("read and write links and pivot offsets, writing version 2 only for scenes that have either", () => {
    const linked = sceneOf(box("n1"), box("n2", {}, { parent: "n1" }));
    expect([sceneToJson(sceneOf(box("n1"))).version, sceneToJson(linked).version]).toEqual([1, 2]);
    expect(sceneToJson(sceneOf(box("n1", {}, { offset: { position: [0, 0, 5] } }))).version).toBe(2);
    expect(sceneFromJson(sceneToJson(linked)).nodes.map((node) => (node as PrimitiveNode).parent)).toEqual([undefined, "n1"]);
    const offset = box("n1", {}, { offset: { position: [0, 0, 5], rotation: [0, 90, 0] } });
    expect(nodeToJson(offset).offset).toEqual({ position: [0, 0, 5], rotation: [0, 90, 0], scale: [1, 1, 1] });
    expect(() => box("n1", {}, { parent: "n1" })).toThrow(/invalid parent/);
    expect(() => box("n1", {}, { offset: { scale: [0, 1, 1] } })).toThrow(/invalid pivot offset scale/);
    expect(linkProblem([box("n1", {}, { parent: "n9" })])).toMatch(/missing from the scene/);
    expect(linkProblem([box("n1", {}, { parent: "n2" }), box("n2", {}, { parent: "n1" })])).toMatch(/linked to itself/);
    expect(() => sceneFromJson(sceneToJson(sceneOf(box("n1", {}, { parent: "n2" }), box("n2", {}, { parent: "n1" }))))).toThrow(SceneError);
    // A newer release's kind of node still places what hangs from it.
    const foreign = nodeFromJson({ id: "n5", kind: "spline", name: "Line001", transform: { position: [0, 0, 7] } });
    close(at(worldMatrix(sceneOf(foreign, box("n6", {}, { parent: "n5" })), "n6")), [0, 0, 7]);
  });

  it("leave a scene without links as it was", () => {
    const scene = addNode(newScene(), box("n1", { position: [3, 4, 5] }));
    expect(worldMatrix(scene, "n1")).toBe(geometryMatrix(scene, "n1"));
    close(at(worldMatrix(scene, "n1")), [3, 4, 5]);
  });
});
