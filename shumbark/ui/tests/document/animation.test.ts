// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { setParam, setTransform } from "../../src/document/edits";
import { translateNodes } from "../../src/hierarchy/moves";
import { collapseNodes, detachFaces } from "../../src/document/editmesh";
import {
  DEFAULT_TIME, keyFrames, keySlopes, nodeAt, paramAt, rangedValue, sceneAt, trackValue, withSlopes, withTangents, type RangeType, type Tangent, type Track,
} from "../../src/document/animation";
import { setRangeTypes } from "../../src/animation/tracks";
import { applyAtFrame, deleteKeys, keyFramesOf, moveKeys, setKeyTangents, setTime } from "../../src/document/keying";
import { type MeshNode, type ObjectNode, type PrimitiveNode, type Vec3 } from "../../src/document/nodes";
import { bindWarp } from "../../src/hierarchy/world";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { DocumentSession } from "../../src/app/session";
import { addModifier, removeModifier, setModifierParam } from "../../src/document/stack";
import { PRIMITIVES } from "../../src/geometry/objects/primitives";

/** Keys as [frame, value, in tangent, out tangent]; tangents left out are Smooth. */
const keys = <V>(...items: [number, V, Tangent?, Tangent?][]): Track<V> =>
  items.map(([frame, value, inTangent = "smooth", outTangent = "smooth"]) => ({ frame, value, inTangent, outTangent }));
const box = (extra: Record<string, unknown> = {}) => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", ...extra }) as PrimitiveNode;
const sceneWith = (...nodes: Scene["nodes"]): Scene => ({ ...newScene(), nodes });
const first = (scene: Scene) => scene.nodes[0] as ObjectNode;
const at = (frame: number, autoKey: boolean) => ({ frame, autoKey });
const moveTo = (position: Vec3) => (scene: Scene) => setTransform(scene, "n1", { ...first(scene).transform, position });

describe("tracks", () => {
  it("go straight, hold or ease in and out between keys, and hold beyond them", () => {
    const line = keys<number>([0, 0, "smooth", "linear"], [10, 100, "linear"]);
    expect([trackValue(line, -5), trackValue(line, 5), trackValue(line, 20)]).toEqual([0, 50, 100]);
    expect(trackValue(keys<number>([0, 0, "smooth", "step"], [10, 100]), 9)).toBe(0);
    expect(trackValue(keys<number>([0, 0], [10, 100, "step"]), 9)).toBe(0);
    const eased = keys<number>([0, 0], [10, 100]);
    // Flat at both ends: slow near the keys, the middle half way.
    expect(trackValue(eased, 1)).toBeLessThan(10);
    expect(trackValue(eased, 5)).toBeCloseTo(50, 9);
    expect(trackValue(eased, 9)).toBeGreaterThan(90);
    const three = keys<number>([0, 0], [10, 100], [20, 0]);
    expect([trackValue(three, 10), trackValue(three, 15)]).toEqual([100, expect.closeTo(50, 9)]);
    expect(trackValue(keys<Vec3>([0, [0, 0, 0], "smooth", "linear"], [4, [4, 8, -4], "linear"]), 1)).toEqual([1, 2, -1]);
  });

  it("slow to a stop at Slow keys, speed up at Fast ones and keep Custom slopes", () => {
    // Leaving slowly and arriving fast: a quarter of the way at half the time.
    expect(trackValue(keys<number>([0, 0, "smooth", "slow"], [10, 100, "fast"]), 5)).toBeCloseTo(25, 9);
    const line = keys<number>([0, 0, "smooth", "linear"], [10, 100, "linear"]);
    expect([keySlopes(line, 0).out, keySlopes(line, 1).in]).toEqual([[10], [10]]);
    expect(keySlopes(keys<number>([0, 0], [10, 50], [20, 100]), 1)).toEqual({ in: [5], out: [5] });
    // Made Custom, a key keeps its shape until its slopes change.
    const eased = keys<number>([0, 0], [10, 50], [20, 100]);
    const custom = withTangents(eased, new Set([10]), "custom");
    expect([custom[1]!.inTangent, custom[1]!.inSlope, trackValue(custom, 4)]).toEqual(["custom", [5], trackValue(eased, 4)]);
    const flat = withSlopes(custom, 10, { in: [0], out: [0] });
    expect([trackValue(flat, 10), trackValue(flat, 9) > trackValue(custom, 9)]).toEqual([50, true]);
    expect(withSlopes(custom, 10, { out: [20] })[1]).toMatchObject({ inSlope: [5], outSlope: [20] });
  });

  it("round whole numbers, keep values in range, blend colours and hold switches", () => {
    const segments = PRIMITIVES.sphere.params.find((spec) => spec.key === "segments")!;
    expect(paramAt(segments, keys<number>([0, 4, "smooth", "linear"], [10, 7, "linear"]), 5)).toBe(6);
    // A curve that overshoots stays within the parameter's range.
    const radius = PRIMITIVES.sphere.params.find((spec) => spec.key === "radius")!;
    expect(paramAt(radius, keys<number>([0, 0], [5, 0], [10, 50]), 4)).toBeGreaterThanOrEqual(0);
    expect(trackValue(keys<string>([0, "#000000", "smooth", "linear"], [10, "#ff8000", "linear"]), 5)).toBe("#804000");
    expect(trackValue(keys<boolean>([0, true], [10, false]), 9)).toBe(true);
  });
});

describe("out-of-range types", () => {
  const ramp = keys([10, 0, "linear", "linear"], [20, 10, "linear", "linear"]);
  const at = (type: RangeType, frame: number) => rangedValue(ramp, frame, ["constant", type]);
  it("hold, cycle, loop, ping-pong, go on or repeat after the last key, and before the first", () => {
    expect([at("constant", 25), at("cycle", 25), at("ping_pong", 25), at("linear", 25), at("relative_repeat", 25)]).toEqual([10, 5, 5, 15, 15]);
    // Loop blends from the last value back to the first over one key's spacing (10 frames).
    expect([at("loop", 25), at("loop", 30), at("loop", 35)]).toEqual([5, 0, 5]);
    expect(rangedValue(ramp, 5, ["cycle", "constant"])).toBe(5);
    expect(rangedValue(keys([0, true], [10, false]), 15, ["linear", "linear"])).toBe(true);
  });

  it("apply in the scene at a frame, travel in files, and are set per track from Track View", () => {
    const spinning = box({ animation: { rotation: [[0, [0, 0, 0], { in: "linear", out: "linear" }], [10, [0, 0, 90], { in: "linear", out: "linear" }]] } });
    const scene: Scene = setRangeTypes({ ...newScene(), nodes: [spinning] }, [{ node: "n1", kind: "transform", channel: "rotation" }], "constant", "relative_repeat");
    const node = scene.nodes[0] as PrimitiveNode;
    expect([node.animation?.ranges, nodeAt(node, 25).transform.rotation]).toEqual([{ rotation: ["constant", "relative_repeat"] }, [0, 0, 225]]);
    expect(sceneFromJson(sceneToJson(scene)).nodes[0]).toEqual(node);
    expect((setRangeTypes(scene, [{ node: "n1", kind: "transform", channel: "rotation" }], "constant", "constant").nodes[0] as PrimitiveNode).animation?.ranges).toBeUndefined();
    expect(() => nodeFromJson({ ...nodeToJson(node), animation: { ...(nodeToJson(node).animation as object), ranges: { rotation: ["sideways", "cycle"] } } })).toThrow(/out-of-range/);
  });
});

describe("the scene at a frame", () => {
  const animated = box({ animation: { position: [[0, [0, 0, 0]], [10, [100, 0, 0], "linear"]], params: { height: [[0, 10], [10, 30]] } } });

  it("shows each object as it stands then, and leaves scenes and values without keys as they are", () => {
    const plain = sceneWith(box());
    expect(sceneAt(plain, 50)).toBe(plain);
    const scene = sceneWith(animated);
    expect(first(sceneAt(scene, 5)).transform.position).toEqual([50, 0, 0]);
    expect((first(sceneAt(scene, 10)) as PrimitiveNode).params.height).toBe(30);
    // Past the last key nothing changes, so the same objects stand from frame to frame and nothing is rebuilt.
    const later = nodeAt(animated, 20), latest = nodeAt(animated, 30);
    expect([latest === later, keyFrames(animated)]).toEqual([true, [0, 10]]);
  });

  it("are written back as keys, frame 0 keeping the old value, with Auto Key on away from frame 0", () => {
    let scene = sceneWith(box());
    expect(applyAtFrame(scene, at(0, true), moveTo([5, 0, 0])).nodes[0]).not.toHaveProperty("animation");
    scene = applyAtFrame(scene, at(20, true), moveTo([40, 0, 0]));
    expect([first(scene).transform.position, first(scene).animation?.position]).toEqual([[0, 0, 0], keys<Vec3>([0, [0, 0, 0]], [20, [40, 0, 0]])]);
    scene = applyAtFrame(scene, at(40, true), (shown) => setParam(shown, "n1", "height", 60));
    expect(first(scene).animation?.params?.height).toEqual(keys<number>([0, 50], [40, 60]));
    // A new object is not keyed.
    const created = applyAtFrame(scene, at(30, true), (shown) => ({ ...shown, nodes: [...shown.nodes, box({ id: "n2", name: "Box002" })] }));
    expect(created.nodes[1]).not.toHaveProperty("animation");
  });

  it("move whole animations with Auto Key off, scales by their ratio, and change values without keys plainly", () => {
    let scene = sceneWith(box({ animation: { position: [[0, [0, 0, 0]], [10, [10, 0, 0]]], scale: [[0, [1, 1, 1]], [10, [2, 2, 2]]] } }));
    scene = applyAtFrame(scene, at(10, false), (shown) => translateNodes(shown, ["n1"], [0, 5, 0]));
    expect(first(scene).animation?.position?.map((key) => key.value)).toEqual([[0, 5, 0], [10, 5, 0]]);
    scene = applyAtFrame(scene, at(10, false), (shown) => setTransform(shown, "n1", { ...first(shown).transform, scale: [4, 4, 4] }));
    expect(first(scene).animation?.scale?.map((key) => key.value)).toEqual([[2, 2, 2], [4, 4, 4]]);
    scene = applyAtFrame(scene, at(10, false), (shown) => setParam(shown, "n1", "width", 33));
    expect([(first(scene) as PrimitiveNode).params.width, first(scene).animation?.params]).toEqual([33, undefined]);
  });

  it("key modifier parameters, drop a removed modifier's keys, and keep only transform keys on Convert to Editable Mesh", () => {
    let scene = addModifier(sceneWith(box()), "n1", "bend", 0).scene;
    const id = (first(scene) as PrimitiveNode).modifiers[0]!.id;
    scene = applyAtFrame(scene, at(10, true), (shown) => setModifierParam(shown, "n1", id, "angle", 90));
    scene = applyAtFrame(scene, at(10, true), moveTo([1, 2, 3]));
    expect(first(scene).animation?.modifiers?.[id]?.angle).toEqual(keys<number>([0, 0], [10, 90]));
    expect((first(sceneAt(scene, 10)) as PrimitiveNode).modifiers[0]).toMatchObject({ params: { angle: 90 } });
    const removed = applyAtFrame(scene, at(10, true), (shown) => removeModifier(shown, "n1", id));
    expect(first(removed).animation?.modifiers).toBeUndefined();
    const mesh = applyAtFrame(scene, at(10, true), (shown) => collapseNodes(shown, ["n1"]));
    expect([first(mesh).type, Object.keys(first(mesh).animation ?? {})]).toEqual(["mesh", ["position"]]);
  });

  it("key edits at frame 0, where keyed values stand as stored, and keep keys when a mesh's stack collapses", () => {
    const scene = sceneWith(box({ animation: { position: [[0, [0, 0, 0]], [20, [100, 0, 0]]], params: { height: [[0, 50], [20, 80]] } } }));
    // At frame 0 the scene shown is the stored scene itself, keys and all.
    expect(sceneAt(scene, 0)).toBe(scene);
    for (const autoKey of [false, true]) {
      const moved = applyAtFrame(scene, at(0, autoKey), moveTo([5, 0, 0]));
      const tall = applyAtFrame(scene, at(0, autoKey), (shown) => setParam(shown, "n1", "height", 70));
      expect([first(sceneAt(moved, 0)).transform.position[0], (first(sceneAt(tall, 0)) as PrimitiveNode).params.height]).toEqual([5, 70]);
    }
    const converted = applyAtFrame(scene, at(0, false), (shown) => collapseNodes(shown, ["n1"]));
    expect([first(converted).type, Object.keys(first(converted).animation ?? {})]).toEqual(["mesh", ["position"]]);
    // A keyed modifier removed at frame 0 takes its keys along, so the next one given its id starts clean.
    let skewed = addModifier(scene, "n1", "skew", 0).scene;
    const skew = (first(skewed) as PrimitiveNode).modifiers[0]!.id;
    skewed = applyAtFrame(skewed, at(10, true), (shown) => setModifierParam(shown, "n1", skew, "amount", 30));
    expect(first(applyAtFrame(skewed, at(0, false), (shown) => removeModifier(shown, "n1", skew))).animation?.modifiers).toBeUndefined();
    // Collapsing an editable mesh's stack, or baking the Ripple it is bound to, keeps where it moves.
    const bent = addModifier(converted, "n1", "bend", 0).scene;
    const collapsed = applyAtFrame(bent, at(10, false), (shown) => collapseNodes(shown, ["n1"]));
    expect([(first(collapsed) as MeshNode).modifiers, first(collapsed).animation?.position]).toEqual([[], first(converted).animation?.position]);
    const rippled = bindWarp({ ...converted, nodes: [...converted.nodes, nodeFromJson({ id: "n2", kind: "ripple", name: "Ripple001" })] }, "n1", "n2");
    const baked = applyAtFrame(rippled, at(10, false), (shown) => collapseNodes(shown, ["n1"], true));
    expect([(first(baked) as MeshNode).warps, first(baked).animation?.position]).toEqual([undefined, first(converted).animation?.position]);
  });

  it("delete, move and retime keys, a value left without keys keeping what it showed", () => {
    const scene = sceneWith(box({ animation: { position: [[0, [0, 0, 0]], [10, [10, 0, 0]], [20, [20, 0, 0]]] } }));
    expect(keyFramesOf(scene, ["n1"])).toEqual([0, 10, 20]);
    const moved = moveKeys(scene, ["n1"], 10, 15);
    expect(keyFramesOf(moved, ["n1"])).toEqual([0, 15, 20]);
    const stepped = setKeyTangents(scene, ["n1"], 0, "step");
    expect(first(sceneAt(stepped, 5)).transform.position).toEqual([0, 0, 0]);
    const bare = deleteKeys(scene, ["n1"], new Set([0, 10, 20]), 10);
    expect([first(bare).animation, first(bare).transform.position]).toEqual([undefined, [10, 0, 0]]);
    expect(setTime(scene, { fps: 25, start: 0, end: 50 }).time).toEqual({ ...DEFAULT_TIME, fps: 25, end: 50 });
  });
});

describe("keys in scene files", () => {
  it("survive a save and an open, with the time settings, and old scenes stay as they were", async () => {
    const node = box({ animation: { position: [[0, [0, 0, 0]], [10, [5, 0, 0], "linear"]], params: { height: [[0, 10, "step"], [5, 20]], future: [[0, "x"]] }, visibility: [[0, 1]] } });
    expect(nodeFromJson(nodeToJson(node))).toEqual(node);
    expect(node.animation?.extra).toEqual({ visibility: [[0, 1]] });
    expect(Object.keys(nodeToJson(box()))).not.toContain("animation");
    const scene = setTime(sceneWith(node), { fps: 24, start: -10, end: 240 });
    expect(sceneToJson(scene).time).toEqual({ fps: 24, start: -10, end: 240 });
    expect(Object.keys(sceneToJson(newScene()))).not.toContain("time");
    const compute = new ComputeClient();
    const { decodeSceneFile, encodeSceneFile } = await import("../../src/files/scene/sceneFile");
    expect((await decodeSceneFile(await encodeSceneFile(scene, [], compute), compute)).scene).toEqual(scene);
  });

  it("read 0.0.11's single word as how a key goes on to the next, and write tangents back as they are", () => {
    const old = box({ animation: { params: { height: [[0, 10, "linear"], [10, 30]] } } });
    expect(old.animation?.params?.height).toEqual(keys<number>([0, 10, "smooth", "linear"], [10, 30, "linear"]));
    expect(trackValue(old.animation!.params!.height!, 5)).toBe(20);
    const custom = box({ animation: { position: [[0, [0, 0, 0], { out: "custom", out_slope: [1, 2, 3] }], [10, [5, 5, 5], { in: "fast" }]] } });
    expect(custom.animation?.position?.[0]).toMatchObject({ inTangent: "smooth", outTangent: "custom", outSlope: [1, 2, 3] });
    expect((nodeToJson(custom).animation as Record<string, unknown>).position).toEqual([[0, [0, 0, 0], { out: "custom", out_slope: [1, 2, 3] }], [10, [5, 5, 5], { in: "fast" }]]);
    expect(nodeFromJson(nodeToJson(custom))).toEqual(custom);
  });

  it("refuse keys out of order, out of range or of an unknown interpolation, and bad time settings", () => {
    expect(() => box({ animation: { position: [[10, [0, 0, 0]], [5, [1, 1, 1]]] } })).toThrow(/whole frames in order/);
    expect(() => box({ animation: { params: { length_segments: [[0, 0]] } } })).toThrow(/out of range/);
    expect(() => box({ animation: { scale: [[0, [0, 1, 1]]] } })).toThrow(/out of range/);
    expect(() => box({ animation: { rotation: [[0, [0, 0, 0], "bezier"]] } })).toThrow(/unknown tangent/);
    expect(() => box({ animation: { rotation: [[0, [0, 0, 0], { in: "custom", in_slope: [1] }]] } })).toThrow(/malformed slope/);
    expect(() => box({ animation: { rotation: [[0, [0, 0, 0], { out: "springy" }]] } })).toThrow(/unknown tangent/);
    const base = sceneToJson(newScene());
    expect(() => sceneFromJson({ ...base, time: { start: 10, end: 10 } })).toThrow(/end on a whole frame after/);
    expect(() => sceneFromJson({ ...base, time: { fps: 0 } })).toThrow(/frame rate/);
  });
});

describe("the session's frame", () => {
  it("stays within the time segment, shows the scene at it and keys edits made there", () => {
    const session = new DocumentSession(new ComputeClient());
    session.apply("Create", (scene) => ({ ...scene, nodes: [box()] }));
    session.setFrame(500);
    expect(session.frame()).toBe(100);
    session.setAutoKey(true);
    session.setFrame(50);
    session.apply("Move", (scene) => translateNodes(scene, ["n1"], [10, 0, 0]));
    expect([first(session.scene()).transform.position, first(session.stored()).transform.position]).toEqual([[10, 0, 0], [0, 0, 0]]);
    session.setFrame(25);
    expect(first(session.scene()).transform.position[0]).toBeCloseTo(5, 9);
    session.undo();
    expect(first(session.stored()).animation).toBeUndefined();
    session.apply("Time", (scene) => setTime(scene, { fps: 30, start: 0, end: 10 }));
    expect(session.frame()).toBe(10);
  });

  it("give a detached part the keys of where its mesh stands, not those of modifiers it does not have", () => {
    let scene = applyAtFrame(sceneWith(box({ animation: { position: [[0, [0, 0, 0]], [20, [100, 0, 0]]] } })), at(0, false), (shown) => collapseNodes(shown, ["n1"]));
    scene = addModifier(scene, "n1", "skew").scene;
    scene = applyAtFrame(scene, at(20, true), (shown) => setModifierParam(shown, "n1", "m1", "amount", 50));
    const { scene: parted, id } = detachFaces(scene, "n1", new Set([0, 1]));
    const detached = parted.nodes.find((node) => node.id === id) as MeshNode;
    expect([Object.keys(detached.animation ?? {}), detached.animation?.position]).toEqual([["position"], first(scene).animation?.position]);
  });
});
