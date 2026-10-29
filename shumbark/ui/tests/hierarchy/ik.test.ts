// @vitest-environment node
import { Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { sceneAt } from "../../src/document/animation";
import { removeNodes } from "../../src/document/edits";
import { type ObjectNode, type SceneNode, type Vec3 } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { applyIk, ikChain, setIk, solveIk } from "../../src/hierarchy/ik";
import { worldMatrix } from "../../src/hierarchy/links";

/** A planar arm of two ten-unit bones along X, and a nub at its end. */
const bone = (id: string, position: Vec3, parent?: string, extra: Record<string, unknown> = {}) =>
  nodeFromJson({ id, kind: "bone", name: `Bone${id.slice(1).padStart(3, "0")}`, params: { length: 10 }, transform: { position }, ...(parent ? { parent } : {}), ...extra });
const arm = (...extra: SceneNode[]): Scene => ({ ...newScene(), nodes: [bone("n1", [0, 0, 0]), bone("n2", [10, 0, 0], "n1"), bone("n3", [10, 0, 0], "n2"), ...extra] });
const at = (scene: Scene, id: string) => new Vector3().setFromMatrixPosition(worldMatrix(scene, id));
const object = (scene: Scene, id: string) => scene.nodes.find((node) => node.id === id) as ObjectNode;

describe("IK", () => {
  it("turns a chain's joints so its end reaches a goal, and straightens towards one out of reach", () => {
    const scene = arm();
    expect(ikChain(scene, "n3")).toEqual(["n2", "n1"]);
    const reached = solveIk(scene, "n3", [10, 10, 0]);
    expect(at(reached, "n3").distanceTo(new Vector3(10, 10, 0))).toBeLessThan(1e-3);
    // The bones stay ten long: only the joints turned.
    expect(at(reached, "n2").length()).toBeCloseTo(10, 6);
    const far = solveIk(scene, "n3", [0, 30, 0]);
    expect(at(far, "n3").distanceTo(new Vector3(0, 20, 0))).toBeLessThan(1e-2);
  });

  it("stops at a terminator and keeps each joint to its active axes and limits", () => {
    const stopped = setIk(arm(), "n2", (ik) => ({ ...ik, terminator: true }));
    expect(ikChain(stopped, "n3")).toEqual(["n2"]);
    expect(object(solveIk(stopped, "n3", [10, 10, 0]), "n1").transform.rotation).toEqual([0, 0, 0]);
    // A hinge about Z that turns at most 30 degrees.
    const hinge = { active: false, limited: false, from: 0, to: 0 };
    const limited = setIk(stopped, "n2", (ik) => ({ ...ik, joints: [hinge, hinge, { active: true, limited: true, from: 0, to: 30 }] }));
    expect(object(solveIk(limited, "n3", [10, 10, 0]), "n2").transform.rotation).toEqual([0, 0, 30]);
    const back = sceneFromJson(sceneToJson(limited));
    expect([object(back, "n2").ik, back.nodes[0]!.type]).toEqual([object(limited, "n2").ik, "bone"]);
  });

  it("keys the chain at every frame when applied, its end following what it is bound to", () => {
    const follow = nodeFromJson({ id: "n4", kind: "dummy", name: "Dummy001", animation: { position: [[0, [20, 0, 0]], [10, [10, 10, 0]]] } });
    const bound = setIk(arm(follow), "n3", (ik) => ({ ...ik, follow: "n4" }));
    const applied = applyIk(bound, "n3", 0, 10)!;
    expect(object(applied, "n1").animation?.rotation?.map((key) => key.frame)).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
    expect(at(sceneAt(applied, 10), "n3").distanceTo(new Vector3(10, 10, 0))).toBeLessThan(1e-3);
    expect(applyIk(arm(), "n3", 0, 10)).toBeUndefined();
  });

  it("lets go of a deleted goal and of deleted members of named selection sets, whose ids later objects may get", () => {
    const follow = nodeFromJson({ id: "n4", kind: "dummy", name: "Dummy001" });
    const bound = { ...setIk(arm(follow), "n3", (ik) => ({ ...ik, follow: "n4" })), selectionSets: [{ name: "Arm", nodes: ["n1", "n4"] }] };
    const removed = removeNodes(bound, new Set(["n4"]));
    expect([object(removed, "n3").ik?.follow, removed.selectionSets]).toEqual([undefined, [{ name: "Arm", nodes: ["n1"] }]]);
    expect(applyIk({ ...removed, nodes: [...removed.nodes, nodeFromJson({ id: "n4", kind: "box", name: "Box001", color: "#1a9a70" })] }, "n3", 0, 10)).toBeUndefined();
  });
});
