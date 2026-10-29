// @vitest-environment node
import { describe, expect, it } from "vitest";
import { trackValue, type Track } from "../../src/document/animation";
import { type ObjectNode, type PrimitiveNode, type Vec3 } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import {
  componentLabels, deleteKeyRefs, keyAt, keyId, moveKeyTimes, pathId, scaleKeyTimes, setKeySlopes, setKeyTangentsOf, setKeyValue, shiftKeyValues,
  trackOf, trackRows, type KeyRef, type TrackPath,
} from "../../src/animation/tracks";

const box = nodeFromJson({
  id: "n1", kind: "box", name: "Box001", color: "#1a9a70",
  modifiers: [{ id: "m1", kind: "bend", params: { angle: 0 } }],
  animation: {
    position: [[0, [0, 0, 0]], [10, [10, 20, 30]], [20, [20, 0, 0]]],
    params: { height_segments: [[0, 1], [10, 4]] },
    modifiers: { m1: { angle: [[0, 0], [30, 90]] } },
  },
}) as PrimitiveNode;
const scene: Scene = { ...newScene(), nodes: [box, nodeFromJson({ id: "n2", kind: "sphere", name: "Sphere001", color: "#1a9a70" })] };
const position: TrackPath = { node: "n1", kind: "transform", channel: "position" };
const segments: TrackPath = { node: "n1", kind: "param", key: "height_segments" };
const angle: TrackPath = { node: "n1", kind: "modifier", modifier: "m1", key: "angle" };
const node = (from: Scene) => from.nodes[0] as ObjectNode;
const frames = (from: Scene, path: TrackPath) => (trackOf(node(from), path) ?? []).map((key) => key.frame);
const values = (from: Scene, path: TrackPath) => (trackOf(node(from), path) as Track<unknown>).map((key) => key.value);

describe("Track View's tracks", () => {
  it("list each animated object and the tracks it has keys on, under their classic names", () => {
    expect(trackRows(scene).map((row) => [row.label, row.frames])).toEqual([
      ["Box001", [0, 10, 20, 30]], ["Position", [0, 10, 20]], ["Height Segs", [0, 10]], ["Bend: Angle", [0, 30]],
    ]);
    expect(trackRows(scene, new Set(["n2"]))).toEqual([]);
    expect([componentLabels(box, position), pathId(angle), keyId({ path: position, frame: 10, component: 1 })]).toEqual([["X", "Y", "Z"], "n1/modifier/m1/angle", "n1/position@10#1"]);
  });

  it("move, copy and scale keys in time, replacing keys they land on, and say where they went", () => {
    const refs: KeyRef[] = [{ path: position, frame: 10 }, { path: angle, frame: 30 }];
    const moved = moveKeyTimes(scene, refs, 10, false, 0);
    expect([frames(moved.scene, position), frames(moved.scene, angle), moved.refs.map((ref) => ref.frame)]).toEqual([[0, 20], [0, 40], [20, 40]]);
    expect(values(moved.scene, position)[1]).toEqual([10, 20, 30]);
    const copied = moveKeyTimes(scene, [{ path: position, frame: 10 }], 5, true, 0);
    expect(frames(copied.scene, position)).toEqual([0, 10, 15, 20]);
    const scaled = scaleKeyTimes(scene, [{ path: position, frame: 10 }, { path: position, frame: 20 }], 0, 1.5, 0);
    expect(frames(scaled.scene, position)).toEqual([0, 15, 30]);
  });

  it("change values number by number, within range, and set tangents and slopes", () => {
    const shifted = shiftKeyValues(scene, [{ path: position, frame: 10, component: 1 }], 5, 0);
    expect(values(shifted, position)[1]).toEqual([10, 25, 30]);
    const whole = shiftKeyValues(scene, [{ path: segments, frame: 10 }], -10.4, 0);
    expect(values(whole, segments)[1]).toBe(1);
    expect(values(setKeyValue(scene, { path: position, frame: 20, component: 2 }, -7, 0), position)[2]).toEqual([20, 0, -7]);
    const linear = setKeyTangentsOf(scene, [{ path: position, frame: 10 }], "linear", "in", 0);
    expect(trackOf(node(linear), position)![1]).toMatchObject({ inTangent: "linear", outTangent: "smooth" });
    const sloped = setKeySlopes(scene, { path: angle, frame: 0 }, { out: [9] }, 0);
    expect(trackOf(node(sloped), angle)![0]).toMatchObject({ outTangent: "custom", outSlope: [9] });
    expect(keyAt(scene, { path: angle, frame: 30 })?.index).toBe(1);
    expect(keyAt(scene, { path: angle, frame: 31 })).toBeUndefined();
  });

  it("delete keys, a track's last ones leaving its value as the frame showed it", () => {
    const at = 15;
    const shown = trackValue(trackOf(box, position) as Track<Vec3>, at);
    const bare = deleteKeyRefs(scene, [0, 10, 20].map((frame) => ({ path: position, frame })), at);
    expect([trackOf(node(bare), position), node(bare).transform.position]).toEqual([undefined, shown]);
    expect(frames(bare, angle)).toEqual([0, 30]);
    const none = deleteKeyRefs(bare, [{ path: angle, frame: 0 }, { path: angle, frame: 30 }, { path: segments, frame: 0 }, { path: segments, frame: 10 }], 30);
    expect([node(none).animation, (node(none) as PrimitiveNode).modifiers[0]]).toEqual([undefined, expect.objectContaining({ params: expect.objectContaining({ angle: 90 }) })]);
  });
});
