// @vitest-environment node
import { Matrix4, Quaternion, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { addNode } from "../../src/document/edits";
import { type PrimitiveNode, type SceneNode, type Transform } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { geometryMatrix, worldMatrix } from "../../src/hierarchy/links";
import {
  alignObjects, alignPivots, centerObjects, centerPivots, moveObjects, movePivots, resetPivots, rotateObjects, rotatePivots, scaleObjects,
} from "../../src/hierarchy/pivots";

// A box 10 wide, 20 long and 30 high stands on its base, so its middle is 15 above its pivot.
const box = (id: string, transform: Partial<Transform> = {}, extra: Record<string, unknown> = {}) => nodeFromJson({
  id, kind: "box", name: `Box${id}`, color: "#1a9a70", params: { width: 10, length: 20, height: 30 }, transform, ...extra,
}) as PrimitiveNode;
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const node = (scene: Scene, id: string) => scene.nodes.find((item) => item.id === id) as PrimitiveNode;
const sameMatrix = (a: Matrix4, b: Matrix4) => a.elements.forEach((value, index) => expect(value).toBeCloseTo(b.elements[index]!, 6));
const at = (matrix: Matrix4) => new Vector3().setFromMatrixPosition(matrix).toArray().map((value) => Math.round(value * 1e6) / 1e6);
const turnOf = (matrix: Matrix4) => { const turn = new Quaternion(); matrix.decompose(new Vector3(), turn, new Vector3()); return turn; };

describe("pivots", () => {
  const scene = sceneOf(box("n1", { position: [10, 0, 0], rotation: [0, 0, 30] }), box("n2", { position: [0, 20, 0] }, { parent: "n1" }));

  it("Affect Pivot Only moves and turns the pivot, and the geometry and children stay", () => {
    for (const changed of [movePivots(scene, ["n1"], [0, 0, 15]), rotatePivots(scene, ["n1"], [1, 0, 0], 40)]) {
      sameMatrix(geometryMatrix(changed, "n1"), geometryMatrix(scene, "n1"));
      sameMatrix(worldMatrix(changed, "n2"), worldMatrix(scene, "n2"));
      expect(node(changed, "n1").offset).toBeDefined();
    }
    expect(at(worldMatrix(movePivots(scene, ["n1"], [0, 0, 15]), "n1"))).toEqual([10, 0, 15]);
    // Moved pivots are stored as a scene file keeps numbers, without float noise.
    expect(node(movePivots(scene, ["n1"], [0, 0, 100 / 3]), "n1").transform.position).toEqual([10, 0, 33.333333333]);
  });

  it("centres a pivot on its geometry, aligns it to the geometry or the world, and resets it", () => {
    const centred = centerPivots(scene, ["n1"]);
    expect(at(worldMatrix(centred, "n1"))).toEqual([10, 0, 15]);
    sameMatrix(geometryMatrix(centred, "n1"), geometryMatrix(scene, "n1"));
    const level = alignPivots(scene, ["n1"], "world");
    expect(turnOf(worldMatrix(level, "n1")).angleTo(new Quaternion())).toBeCloseTo(0, 6);
    sameMatrix(geometryMatrix(level, "n1"), geometryMatrix(scene, "n1"));
    const back = alignPivots(level, ["n1"], "object");
    expect(turnOf(worldMatrix(back, "n1")).angleTo(turnOf(geometryMatrix(scene, "n1")))).toBeCloseTo(0, 6);
    const reset = resetPivots(centred, ["n1"]);
    expect([node(reset, "n1").offset, at(worldMatrix(reset, "n1"))]).toEqual([undefined, [10, 0, 0]]);
    sameMatrix(worldMatrix(reset, "n2"), worldMatrix(scene, "n2"));
  });

  it("Affect Object Only moves, turns and scales the geometry, and the pivot and children stay", () => {
    const changes = [moveObjects(scene, ["n1"], [0, 0, 5]), rotateObjects(scene, ["n1"], [0, 0, 1], 90), scaleObjects(scene, ["n1"], 2)];
    for (const changed of changes) {
      expect(node(changed, "n1").transform).toBe(node(scene, "n1").transform);
      sameMatrix(worldMatrix(changed, "n2"), worldMatrix(scene, "n2"));
    }
    expect(at(geometryMatrix(changes[0]!, "n1"))).toEqual([10, 0, 5]);
    // Centre to Pivot brings the geometry's middle down onto the pivot; Align to World and to Pivot turn it.
    expect(at(geometryMatrix(centerObjects(scene, ["n1"]), "n1"))).toEqual([10, 0, -15]);
    const level = alignObjects(scene, ["n1"], "world");
    expect(turnOf(geometryMatrix(level, "n1")).angleTo(new Quaternion())).toBeCloseTo(0, 6);
    expect(node(alignObjects(level, ["n1"], "pivot"), "n1").offset).toBeUndefined();
  });

  it("never key a pivot, even with Auto Key on", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", (current) => addNode(current, box("n1")));
    session.setAutoKey(true);
    session.setFrame(20);
    const gesture = session.gesture("Move Pivot", undefined, { autoKey: false });
    gesture.update((current) => movePivots(current, ["n1"], [5, 0, 0]));
    gesture.commit();
    expect([node(session.stored(), "n1").animation, node(session.stored(), "n1").transform.position]).toEqual([undefined, [5, 0, 0]]);
  });
});
