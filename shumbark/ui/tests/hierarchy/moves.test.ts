// @vitest-environment node
import { Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { type PrimitiveNode, type SceneNode, type Transform } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { worldMatrix } from "../../src/hierarchy/links";
import { rotateNodes, scaleNodes, translateNodes } from "../../src/hierarchy/moves";

const box = (id: string, transform: Partial<Transform> = {}, extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "box", name: `Box${id}`, color: "#1a9a70", transform, ...extra }) as PrimitiveNode;
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const transform = (scene: Scene, id: string) => (scene.nodes.find((node) => node.id === id) as PrimitiveNode).transform;
const at = (scene: Scene, id: string) => new Vector3().setFromMatrixPosition(worldMatrix(scene, id)).toArray().map((value) => Math.round(value * 1e6) / 1e6);

describe("moves under parents", () => {
  // The parent turns its children a quarter turn about Z and doubles them.
  const scene = sceneOf(box("n1", { position: [10, 0, 0], rotation: [0, 0, 90], scale: [2, 2, 2] }), box("n2", { position: [5, 0, 0] }, { parent: "n1" }));

  it("move a child along the world's axes, whatever its parent's turn and scale", () => {
    const moved = translateNodes(scene, ["n2"], [10, 0, 0]);
    expect(transform(moved, "n2").position).toEqual([5, -5, 0]);
    expect(at(moved, "n2")).toEqual([20, 10, 0]);
  });

  it("turn and scale a child about world axes and points", () => {
    const turned = rotateNodes(scene, ["n2"], [0, 0, 1], 90, [10, 0, 0]);
    expect(at(turned, "n2")).toEqual([0, 0, 0]);
    expect(transform(turned, "n2").rotation).toEqual([0, 0, 90]);
    const tipped = rotateNodes(scene, ["n2"], [1, 0, 0], 90);
    // A turn about the world's X is a turn about the child's own Y here, as its parent turned X onto Y.
    expect(transform(tipped, "n2").rotation.map(Math.round)).toEqual([0, -90, 0]);
    const scaled = scaleNodes(scene, ["n2"], 2, [10, 0, 0]);
    expect([transform(scaled, "n2").scale, at(scaled, "n2")]).toEqual([[2, 2, 2], [10, 20, 0]]);
  });

  it("move only the objects whose parents stay: a selected child goes with its selected parent", () => {
    const both = translateNodes(scene, ["n1", "n2"], [0, 0, 5]);
    expect([transform(both, "n1").position, transform(both, "n2").position, at(both, "n2")]).toEqual([[10, 0, 5], [5, 0, 0], [10, 10, 5]]);
    const turned = rotateNodes(scene, ["n2", "n1"], [0, 0, 1], 90);
    expect(transform(turned, "n2")).toBe(transform(scene, "n2"));
  });
});
