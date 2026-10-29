// @vitest-environment node
import { describe, expect, it } from "vitest";
import { modifierSpecs, sceneAt } from "../../src/document/animation";
import { evaluateNode, stackInput } from "../../src/document/evaluate";
import type { GeometryNode, Modifier } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { removeMorphChannel, setModifierParam, setMorphChannel } from "../../src/document/stack";

/** A box with a Morph, and the same box twice as tall: its vertices, one for one, are the channel's target. */
const box = (height: number, extra: Record<string, unknown> = {}) => nodeFromJson({
  id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { width: 20, length: 20, height }, modifiers: [{ id: "m1", kind: "morph", params: {} }], ...extra,
}) as GeometryNode;
const tallest = (scene: Scene) => {
  const positions = evaluateNode(scene.nodes[0] as GeometryNode).mesh.positions;
  return Math.max(...positions.filter((_, at) => at % 3 === 2));
};
const morph = (scene: Scene) => (scene.nodes[0] as GeometryNode).modifiers[0] as Modifier;
/** A scene whose box has channel 1 moving it from 10 tall to 20, at `amount` percent. */
const morphed = (amount: number, extra: Record<string, unknown> = {}) => {
  const node = box(10, extra), base = stackInput(node, "m1").positions;
  const target = evaluateNode(box(20, { modifiers: [] })).mesh.positions;
  const deltas = Float32Array.from(target, (value, at) => value - base[at]!);
  let scene: Scene = { ...newScene(), nodes: [node] };
  scene = setMorphChannel(scene, "n1", "m1", { slot: 1, name: "Tall", deltas });
  return setModifierParam(scene, "n1", "m1", "channel_1", amount);
};

describe("Morph", () => {
  it("blend the mesh towards its channels by their amounts, keyed or not, past 100% too", () => {
    expect([tallest(morphed(0)), tallest(morphed(50)), tallest(morphed(100)), tallest(morphed(150))]).toEqual([10, 15, 20, 25]);
    // Keys on the channel's amount move the shape through the frames.
    const keyed = morphed(0, { animation: { modifiers: { m1: { channel_1: [[0, 0], [10, 100]] } } } });
    expect(tallest(sceneAt(keyed, 5))).toBeCloseTo(15, 3);
    // The Track View and keys name the channel after its target.
    expect(modifierSpecs(morph(keyed)).find((spec) => spec.key === "channel_1")?.label).toBe("1: Tall");
  });

  it("leave out a channel made for a mesh with another vertex count, and say so", () => {
    const scene = morphed(100);
    const fewer = { ...morph(scene), channels: [{ ...morph(scene).channels![0]!, deltas: new Float32Array(9) }] };
    const node = { ...(scene.nodes[0] as GeometryNode), modifiers: [fewer] };
    expect([tallest({ ...scene, nodes: [node] }), evaluateNode(node).notes.get("m1")]).toEqual([10, "Channel 1 (Tall) was made for a mesh with another vertex count, so it is left out."]);
  });

  it("keep its channels through a file, refuse malformed ones, and take one out with its amount and keys", () => {
    const keyed = morphed(40, { animation: { modifiers: { m1: { channel_1: [[0, 0], [10, 100]], channel_2: [[0, 5], [10, 6]] } } } });
    const back = nodeFromJson(nodeToJson(keyed.nodes[0]!)) as GeometryNode;
    expect((back.modifiers[0] as Modifier).channels).toEqual(morph(keyed).channels);
    const json = nodeToJson(keyed.nodes[0]!) as { modifiers: Record<string, unknown>[] };
    for (const channels of [[{ slot: 0, name: "Tall", deltas: "" }], [{ slot: 1, name: "Tall", deltas: "AAAA" }], [{ slot: 1, name: 3, deltas: "" }], "none"]) {
      expect(() => nodeFromJson({ ...json, modifiers: [{ ...json.modifiers[0], channels }] })).toThrow(/Morph channels of a modifier on Box001 are malformed/);
    }
    const removed = removeMorphChannel(keyed, "n1", "m1", 1);
    const node = removed.nodes[0] as GeometryNode;
    expect([morph(removed).channels, morph(removed).params.channel_1, node.animation?.modifiers?.m1?.channel_1, node.animation?.modifiers?.m1?.channel_2?.length])
      .toEqual([undefined, 0, undefined, 2]);
    // Once its last keys go, so does the node's animation.
    const bare = removeMorphChannel(morphed(40, { animation: { modifiers: { m1: { channel_1: [[0, 0], [10, 100]] } } } }), "n1", "m1", 1);
    expect((bare.nodes[0] as GeometryNode).animation).toBeUndefined();
  });
});
