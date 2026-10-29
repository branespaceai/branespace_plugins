// @vitest-environment node
import { describe, expect, it } from "vitest";
import { collapseNodes } from "../../src/document/editmesh";
import { removeNodes, setParam } from "../../src/document/edits";
import { evaluateNode } from "../../src/document/evaluate";
import { type GeometryNode, type MeshNode, type SceneNode } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { addSkin, addSkinBone, removeSkin, removeSkinBone, setEnvelope, skinMesh, skinWeights, useEnvelopes } from "../../src/hierarchy/skin";

/** A bar 40 long along X, 10 across, on the grid; two bones of 20 along its middle, the second turnable. */
const bar = () => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { width: 40, length: 10, height: 10 } });
const bones = (turn = 0): SceneNode[] => [
  nodeFromJson({ id: "n2", kind: "bone", name: "Bone001", params: { length: 20 }, transform: { position: [-20, 0, 5] } }),
  nodeFromJson({ id: "n3", kind: "bone", name: "Bone002", params: { length: 20 }, parent: "n2", transform: { position: [20, 0, 0], rotation: [0, 0, turn] } }),
];
const skinned = (): Scene => {
  let scene: Scene = { ...newScene(), nodes: [bar(), ...bones()] };
  scene = addSkinBone(addSkinBone(addSkin(scene, "n1"), "n1", "n2"), "n1", "n3");
  return setEnvelope(scene, "n1", 2, 8);
};
const mesh = (scene: Scene) => skinMesh(scene, scene.nodes[0] as GeometryNode, evaluateNode(scene.nodes[0] as GeometryNode).mesh);
const vertex = (positions: Float32Array, at: [number, number, number]) => {
  for (let index = 0; index < positions.length; index += 3) if ([0, 1, 2].every((axis) => Math.abs(positions[index + axis]! - at[axis]!) < 1e-6)) return index / 3;
  return -1;
};

describe("skin", () => {
  it("weighs each vertex by the envelopes, all of it to the nearest bone where none reaches", () => {
    const scene = skinned();
    const node = scene.nodes[0] as GeometryNode;
    const own = evaluateNode(node).mesh;
    const weights = skinWeights(scene, own, node.skin!);
    const end = vertex(own.positions, [20, -5, 0]), start = vertex(own.positions, [-20, -5, 0]);
    expect([weights[end * 2], weights[end * 2 + 1], weights[start * 2], weights[start * 2 + 1]]).toEqual([0, 1, 1, 0]);
    // Unmoved bones leave the mesh as it is.
    expect(mesh(scene)).not.toBe(own);
    expect(Array.from(mesh(scene).positions).map((value) => Math.round(value * 1e4) / 1e4)).toEqual(Array.from(own.positions).map((value) => Math.round(value * 1e4) / 1e4));
  });

  it("bends the mesh as its bones turn, the far end swinging round the joint", () => {
    const scene = skinned();
    const turned = { ...scene, nodes: [scene.nodes[0]!, ...bones(90)] };
    const own = evaluateNode(scene.nodes[0] as GeometryNode).mesh;
    const bent = mesh(turned).positions;
    const at = vertex(own.positions, [20, -5, 0]);
    // From the joint at (0, 0, 5): (20, -5, -5) turned a quarter about Z is (5, 20, -5).
    expect([bent[at * 3], bent[at * 3 + 1], bent[at * 3 + 2]].map((value) => Math.round(value! * 1e4) / 1e4)).toEqual([5, 20, 0]);
    // The same bones give the same mesh object back.
    expect(mesh(turned)).toBe(mesh(turned));
  });

  it("keep a file's weights through a save and an open, share out a removed bone's, and give way to envelopes on request", () => {
    let scene = skinned();
    const node = () => scene.nodes[0] as GeometryNode;
    const count = evaluateNode(node()).mesh.positions.length / 3;
    const weights = { bones: Uint16Array.from({ length: count * 4 }, (_, slot) => (slot % 4 === 1 ? 1 : 0)), amounts: Float32Array.from({ length: count * 4 }, (_, slot) => (slot % 4 < 2 ? 0.5 : 0)) };
    scene = { ...scene, nodes: [{ ...node(), skin: { ...node().skin!, weights } }, ...scene.nodes.slice(1)] };
    const dense = skinWeights(scene, evaluateNode(node()).mesh, node().skin!);
    expect([dense[0], dense[1], dense.length]).toEqual([0.5, 0.5, count * 2]);
    expect((sceneFromJson(sceneToJson(scene)).nodes[0] as GeometryNode).skin).toEqual(node().skin);
    const left = (removeSkinBone(scene, "n1", "n2").nodes[0] as GeometryNode).skin!;
    expect([left.bones.length, left.weights!.bones[0], left.weights!.amounts[0], left.weights!.amounts[1]]).toEqual([1, 0, 0, 1]);
    expect((useEnvelopes(scene, "n1").nodes[0] as GeometryNode).skin!.weights).toBeUndefined();
  });

  it("weighs the vertices again when a bone's Length moves where it ends", () => {
    // Envelopes reaching 30, over a bar of eight segments, so how far each bone reaches decides the weights.
    let scene: Scene = { ...newScene(), nodes: [nodeFromJson({ ...nodeToJson(bar()), params: { width: 40, length: 10, height: 10, width_segments: 8 } }), ...bones()] };
    scene = setEnvelope(addSkinBone(addSkinBone(addSkin(scene, "n1"), "n1", "n2"), "n1", "n3"), "n1", 2, 30);
    const posed: Scene = { ...scene, nodes: [scene.nodes[0]!, ...bones(90)] };
    mesh(posed);
    // Only the Length changes: the bones stand where they stood, their world matrices with them.
    const shorter = setParam(posed, "n3", "length", 2);
    const node = shorter.nodes[0] as GeometryNode;
    // A copy of the stack's mesh is never in the cache, so it is skinned afresh.
    const fresh = skinMesh(shorter, node, { ...evaluateNode(node).mesh });
    expect(Array.from(mesh(shorter).positions)).toEqual(Array.from(fresh.positions));
  });

  it("lets go of a deleted bone (whose id a later object may get), round-trips through the file, and comes off again", () => {
    const scene = skinned();
    const gone = removeNodes(scene, new Set(["n3"]));
    expect((gone.nodes[0] as GeometryNode).skin!.bones.map((bone) => bone.node)).toEqual(["n2"]);
    expect(mesh(gone).positions.length).toBe(evaluateNode(gone.nodes[0] as GeometryNode).mesh.positions.length);
    const back = sceneFromJson(sceneToJson(scene));
    expect((back.nodes[0] as GeometryNode).skin).toEqual((scene.nodes[0] as GeometryNode).skin);
    expect((removeSkin(scene, "n1").nodes[0] as GeometryNode).skin).toBeUndefined();
    expect(() => sceneFromJson({ ...sceneToJson(scene), nodes: [{ ...(sceneToJson(scene).nodes as Record<string, unknown>[])[0], skin: { bind: [1], inner: 0, outer: 1, bones: [] } }] }))
      .toThrow(/skin of Box001 is malformed/);
  });

  it("bakes the pose its bones give it when collapsed into an editable mesh", () => {
    const scene = skinned();
    const turned = { ...scene, nodes: [scene.nodes[0]!, ...bones(90)] };
    const baked = collapseNodes(turned, ["n1"], true).nodes[0] as MeshNode;
    expect([baked.type, baked.skin]).toEqual(["mesh", undefined]);
    expect(Array.from(baked.mesh.positions)).toEqual(Array.from(mesh(turned).positions));
  });
});
