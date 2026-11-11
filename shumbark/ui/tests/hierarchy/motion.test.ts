// @vitest-environment node
import { Matrix4, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { sceneAt } from "../../src/document/animation";
import { cloneNodes, removeNodes, setTransform } from "../../src/document/edits";
import { type CameraNode, type ObjectNode, type PrimitiveNode, type SceneNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, SceneError, type Scene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { trackRows } from "../../src/animation/tracks";
import { controllerRefusal, removeController, setController, setControllerParam } from "../../src/hierarchy/controllers";
import { linkNodes } from "../../src/hierarchy/linking";
import { inWorld, worldMatrix } from "../../src/hierarchy/links";

const box = (id: string, extra: Record<string, unknown> = {}) => nodeFromJson({ id, kind: "box", name: `Box${id}`, color: "#1a9a70", ...extra }) as PrimitiveNode;
const line = (id: string, points: [number, number, number][], extra: Record<string, unknown> = {}) => nodeFromJson({
  id, kind: "editable_spline", name: `Line${id}`, color: "#e5a50a", splines: [{ closed: false, knots: points.map((point) => ["corner", point]) }], ...extra,
});
const target = () => nodeFromJson({ id: "n1", kind: "target", name: "Camera001.Target" });
const camera = (position: [number, number, number] = [100, 0, 0]) => nodeFromJson({
  id: "n2", kind: "camera", name: "Camera001", transform: { position }, motion: { rotation: { kind: "look_at", node: "n1", params: { axis: "z", flip: true } } },
}) as CameraNode;
const sceneOf = (...nodes: SceneNode[]): Scene => ({ ...newScene(), nodes });
const at = (matrix: Matrix4) => new Vector3().setFromMatrixPosition(matrix).toArray();
const axis = (matrix: Matrix4, index: 0 | 1 | 2) => {
  const axes = [new Vector3(), new Vector3(), new Vector3()] as const;
  matrix.extractBasis(...axes);
  return axes[index].normalize().toArray();
};
const close = (actual: readonly number[], expected: readonly number[], digits = 6) => actual.forEach((value, index) => expect(value).toBeCloseTo(expected[index]!, digits));
const object = (scene: Scene, id: string) => scene.nodes.find((node) => node.id === id) as ObjectNode;

describe("the Path controller", () => {
  it("stands an object on its path at % Along Path, keyed from 0 to 100 over the active time segment", () => {
    const scene = setController(sceneOf(line("n1", [[0, 0, 0], [100, 0, 0]], { transform: { position: [0, 20, 0] } }), box("n2", { transform: { position: [5, 5, 5] } })), "n2", "position", "n1");
    expect(object(scene, "n2").animation?.motion?.position?.percent?.map((key) => [key.frame, key.value])).toEqual([[0, 0], [100, 100]]);
    close(at(worldMatrix(scene, "n2")), [0, 20, 0]);
    close(at(worldMatrix(sceneAt(scene, 50), "n2")), [50, 20, 0]);
    // Smooth keys ease in and out: a quarter of the way through the time is 15.625 per cent of the way along.
    close(at(worldMatrix(sceneAt(scene, 25), "n2")), [15.625, 20, 0]);
    // What hangs from the follower goes with it.
    const child = box("n3", { parent: "n2", transform: { position: [0, 0, 10] } });
    close(at(worldMatrix(sceneAt({ ...scene, nodes: [...scene.nodes, child] }, 50), "n3")), [50, 20, 10]);
  });

  it("turns a follower along its path with Follow and leans it into the path's turns with Bank", () => {
    const follow = { kind: "path", node: "n1", params: { percent: 50, follow: true } };
    const scene = sceneOf(line("n1", [[0, 0, 0], [0, 100, 0]]), box("n2", { motion: { position: follow } }));
    close(axis(worldMatrix(scene, "n2"), 0), [0, 1, 0]);
    close(axis(worldMatrix(scene, "n2"), 2), [0, 0, 1]);
    const flipped = setControllerParam(setControllerParam(scene, "n2", "position", "axis", "y"), "n2", "position", "flip", true);
    close(axis(worldMatrix(flipped, "n2"), 1), [0, -1, 0]);
    // Round a circle, a full turn's worth of turning leans it 45 degrees at Bank Amount 1, its top towards the middle
    // (to within what drawing the circle as a polyline measures).
    const ring = nodeFromJson({ id: "n1", kind: "circle", name: "Circle001", color: "#3c73c8", params: { radius: 50, steps: 20 } });
    const banked = sceneOf(ring, box("n2", { motion: { position: { kind: "path", node: "n1", params: { percent: 10, follow: true, bank: true, bank_amount: 1, smoothness: 0 } } } }));
    const world = worldMatrix(banked, "n2");
    const inward = new Vector3().sub(new Vector3().setFromMatrixPosition(world)).normalize();
    expect(new Vector3(...axis(world, 2)).dot(inward)).toBeCloseTo(Math.SQRT1_2, 1);
    // Mirrored, the circle runs the other way round: the lean still goes towards the middle.
    const mirrored = sceneOf({ ...(ring as ObjectNode), transform: { ...(ring as ObjectNode).transform, scale: [-1, 1, 1] } } as SceneNode, banked.nodes[1]!);
    const leaning = worldMatrix(mirrored, "n2");
    const middle = new Vector3().sub(new Vector3().setFromMatrixPosition(leaning)).normalize();
    expect(new Vector3(...axis(leaning, 2)).dot(middle)).toBeCloseTo(Math.SQRT1_2, 1);
  });
});

describe("Look At", () => {
  it("aims a camera's -Z at its target, upright and rolled by Roll, and has it see the target at its target distance", () => {
    const scene = sceneOf(target(), camera());
    close(axis(worldMatrix(scene, "n2"), 2), [1, 0, 0]);
    close(axis(worldMatrix(scene, "n2"), 1), [0, 0, 1]);
    expect(inWorld(scene, scene.nodes[1] as CameraNode).params.target_distance).toBeCloseTo(100, 9);
    // Straight down from above, it sees what the Top view does.
    const above = setTransform(scene, "n2", { position: [0, 0, 50], rotation: [0, 0, 0], scale: [1, 1, 1] });
    close(axis(worldMatrix(above, "n2"), 0), [1, 0, 0]);
    close(axis(worldMatrix(above, "n2"), 1), [0, 1, 0]);
    close(axis(worldMatrix(setControllerParam(scene, "n2", "rotation", "roll", 90), "n2"), 1), [0, 1, 0]);
    // Moving the target turns the camera after it.
    const moved = setTransform(scene, "n1", { position: [100, 50, 0], rotation: [0, 0, 0], scale: [1, 1, 1] });
    close(axis(worldMatrix(moved, "n2"), 2), [0, -1, 0]);
  });

  it("refuses loops through links and controllers, in edits and in files, and writes scene version 3", () => {
    const hanging = sceneOf(line("n1", [[0, 0, 0], [10, 0, 0]], { parent: "n2" }), box("n2"));
    expect(controllerRefusal(hanging, "n2", "position", "n1")).toBe("Linen1 stands by Boxn2, through its links or controllers, so Boxn2 cannot follow it.");
    expect(controllerRefusal(hanging, "n2", "rotation", "n2")).toBe("Boxn2 cannot look at itself.");
    expect(controllerRefusal(sceneOf(box("n1"), box("n2")), "n2", "position", "n1")).toBe("Boxn1 is not a shape, or its modifiers have made a mesh of it.");
    const pair = sceneOf(target(), camera());
    expect(linkNodes(pair, ["n1"], "n2").refused).toEqual(["Camera001.Target cannot hang from Camera001, which follows or looks at it."]);
    const json = sceneToJson(pair);
    expect(json.version).toBe(3);
    expect(sceneFromJson(json).nodes).toEqual(pair.nodes);
    const nodes = json.nodes as Record<string, unknown>[];
    expect(() => sceneFromJson({ ...json, nodes: [nodes[1]] })).toThrow(new SceneError("Camera001 follows or looks at an object that is missing from the scene."));
    expect(() => sceneFromJson({ ...json, nodes: [{ ...nodes[0], parent: "n2" }, nodes[1]] })).toThrow(/stands by itself/);
    expect(() => nodeFromJson({ ...nodes[1], motion: { rotation: { kind: "spin", node: "n1" } } })).toThrow(/does not know/);
    expect(() => nodeFromJson({ ...nodes[1], animation: { motion: { position: { percent: [[0, 1]] } } } })).toThrow(/does not have/);
  });
});

describe("targets and controllers in edits", () => {
  it("delete and clone a target with its camera, and leave a follower where it stood when its path goes", () => {
    const pair = sceneOf(target(), camera(), box("n3"));
    expect(removeNodes(pair, new Set(["n1"])).nodes.map((node) => node.id)).toEqual(["n3"]);
    expect(removeNodes(pair, new Set(["n2"])).nodes.map((node) => node.id)).toEqual(["n3"]);
    const cloned = cloneNodes(pair, ["n2"]);
    expect(cloned.ids).toEqual(["n4", "n5"]);
    expect(cloned.scene.nodes.slice(3).map((node) => [node.name, (node as ObjectNode).motion?.rotation?.node])).toEqual([["Camera002.Target", undefined], ["Camera002", "n4"]]);
    // Without its target, a camera that looked at an object of its own keeps its last turn and the distance it saw.
    const looking = sceneOf(box("n1"), camera());
    const left = removeNodes(looking, new Set(["n1"])).nodes[0] as CameraNode;
    expect([left.motion, left.params.target_distance]).toEqual([undefined, 100]);
    close(axis(worldMatrix(sceneOf(left), "n2"), 2), [1, 0, 0]);
    const following = sceneAt(setController(sceneOf(line("n1", [[0, 0, 0], [100, 0, 0]]), box("n2")), "n2", "position", "n1"), 50);
    const stayed = removeNodes(following, new Set(["n1"])).nodes[0] as PrimitiveNode;
    expect([stayed.motion, stayed.animation, stayed.transform.position]).toEqual([undefined, undefined, [50, 0, 0]]);
  });

  it("key % Along Path with Auto Key, move its keys without, list it in Track View, and drop the keys with the controller", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Setup", () => setController(sceneOf(line("n1", [[0, 0, 0], [100, 0, 0]]), box("n2")), "n2", "position", "n1"));
    const keys = () => object(session.stored(), "n2").animation?.motion?.position?.percent?.map((key) => [key.frame, key.value]);
    session.setFrame(30);
    session.setAutoKey(true);
    session.apply("Change % Along Path", (scene) => setControllerParam(scene, "n2", "position", "percent", 80));
    expect(keys()).toEqual([[0, 0], [30, 80], [100, 100]]);
    expect(trackRows(session.stored()).map((row) => row.label)).toEqual(["Boxn2", "Path: % Along Path"]);
    session.setAutoKey(false);
    session.apply("Change % Along Path", (scene) => setControllerParam(scene, "n2", "position", "percent", 90));
    expect(keys()).toEqual([[0, 10], [30, 90], [100, 110]]);
    session.apply("Remove Path", (scene) => removeController(scene, "n2", "position"));
    expect([object(session.stored(), "n2").motion, object(session.stored(), "n2").animation, at(worldMatrix(session.stored(), "n2"))]).toEqual([undefined, undefined, [90, 0, 0]]);
  });
});
