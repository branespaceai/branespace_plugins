// @vitest-environment node
/**
 * Saved scenes open again: what an import, a skin edit or an FFD left in a scene must be what the scene file reader
 * accepts, or the whole scene is lost at the next open.
 */
import { Matrix4 } from "three";
import { describe, expect, it } from "vitest";
import { removeNodes } from "../../src/document/edits";
import type { GeometryNode, MeshNode, Modifier } from "../../src/document/nodes";
import { nodeFromJson, nodeToJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { addModifier, moveLatticePoints } from "../../src/document/stack";
import { readGltf } from "../../src/files/exchange/gltf";
import { placeModel } from "../../src/files/exchange/model";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";
import { removeSkinBone } from "../../src/hierarchy/skin";
import { ComputeClient } from "../../src/platform/compute/client";
import { Kit } from "../support/gltfKit";

const compute = new ComputeClient();
const IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
const base64 = (bytes: Uint8Array) => { let text = ""; for (const byte of bytes) text += String.fromCharCode(byte); return btoa(text); };

async function reopened(scene: Scene): Promise<string> {
  try {
    await decodeSceneFile(await encodeSceneFile(scene, [], compute), compute);
    return "opened";
  } catch (error) {
    return `refused: ${(error as Error).message}`;
  }
}

/** A box skinned to one bone with a file's weights (every vertex wholly on the bone), as a glTF import leaves it. */
function skinned(): Scene {
  const vertices = 8, bones = new Uint16Array(vertices * 4), amounts = new Float32Array(vertices * 4);
  for (let vertex = 0; vertex < vertices; vertex += 1) amounts[vertex * 4] = 1;
  const box = nodeFromJson({
    id: "n1", kind: "box", name: "Body", color: "#1a9a70",
    skin: { bind: IDENTITY, inner: 1, outer: 3, bones: [{ node: "n2", bind: IDENTITY }], weights: { bones: base64(new Uint8Array(bones.buffer)), amounts: base64(new Uint8Array(amounts.buffer)) } },
  });
  return { ...newScene(), nodes: [box, nodeFromJson({ id: "n2", kind: "bone", name: "Bone001", params: { length: 20 } })] };
}

describe("a skin that loses its last bone", () => {
  it("drops the file's weights with it, so that its scene opens again", async () => {
    const deleted = removeNodes(skinned(), new Set(["n2"]));
    expect((deleted.nodes[0] as GeometryNode).skin).toMatchObject({ bones: [] });
    expect((deleted.nodes[0] as GeometryNode).skin).not.toHaveProperty("weights");
    expect(await reopened(deleted)).toBe("opened");
    expect(await reopened(removeSkinBone(skinned(), "n1", "n2"))).toBe("opened");
  });

  it("opens as 0.0.29 to 0.0.42 saved it, with weights of no bone, which weigh nothing", () => {
    const node = nodeFromJson({
      id: "n1", kind: "box", name: "Body", color: "#1a9a70",
      skin: { bind: IDENTITY, inner: 1, outer: 3, bones: [], weights: { bones: base64(new Uint8Array(64)), amounts: base64(new Uint8Array(128)) } },
    }) as GeometryNode;
    expect(node.skin).toMatchObject({ bones: [] });
    expect(node.skin).not.toHaveProperty("weights");
  });
});

/** One triangle named Tri, with what `extra` adds to its file. */
function triangle(extra: (kit: Kit) => { attributes?: Record<string, number>; primitive?: Record<string, unknown>; rest?: Record<string, unknown> }): Uint8Array {
  const kit = new Kit();
  const position = kit.floats([0, 0, 0, 1, 0, 0, 0, 1, 0], "VEC3", { min: [0, 0, 0], max: [1, 1, 0] });
  const { attributes = {}, primitive = {}, rest = {} } = extra(kit);
  return kit.bytes({
    scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0, name: "Tri" }],
    meshes: [{ primitives: [{ attributes: { POSITION: position, ...attributes }, ...primitive }] }], ...rest,
  });
}

function imported(bytes: Uint8Array) {
  const model = readGltf(bytes, "test");
  return { model, ...placeModel(newScene(), model, { up: model.up, scale: 1 }) };
}

describe("an imported glTF model saved in a scene", () => {
  it("comes without texture coordinates beyond a million, and its scene opens again", async () => {
    const { model, scene } = imported(triangle((kit) => ({ attributes: { TEXCOORD_0: kit.floats([0, 0, 2e6, 0, 0, 1], "VEC2") } })));
    expect(model.notes).toContain("Texture coordinates beyond a million were left out.");
    expect((scene.nodes[0] as MeshNode).modifiers).toEqual([]);
    expect(await reopened(scene)).toBe("opened");
  });

  it("comes without morph targets that move it beyond the scene's limits, and its scene opens again", async () => {
    const { scene, notes } = imported(triangle((kit) => ({
      primitive: { targets: [{ POSITION: kit.floats([0, 0, 0, 0, 0, 0, 0, 2e9, 0], "VEC3", { min: [0, 0, 0], max: [0, 2e9, 0] }) }] },
    })));
    expect(notes).toEqual(["The morph targets of Tri move it beyond the scene's limits and were left out."]);
    expect((scene.nodes[0] as MeshNode).modifiers).toEqual([]);
    expect(await reopened(scene)).toBe("opened");
  });

  it("is keyed to the last frame a scene keeps when its animation runs longer, and its scene opens again", async () => {
    const { scene, notes } = imported(triangle((kit) => {
      const times = kit.floats([0, 40000], "SCALAR", { min: [0], max: [40000] }), moves = kit.floats([0, 0, 0, 10, 0, 0], "VEC3");
      return { rest: { animations: [{ samplers: [{ input: times, output: moves }], channels: [{ sampler: 0, target: { node: 0, path: "translation" } }] }] } };
    }));
    expect(notes).toEqual(["The animation was cut at frame 1,000,000, the last a scene keeps."]);
    expect(scene.time.end).toBe(1_000_000);
    expect(await reopened(scene)).toBe("opened");
  });
});

describe("an FFD on a flat object", () => {
  it("opens again after a control point was pulled far out of the object's plane", async () => {
    const plane = nodeFromJson({ id: "n1", kind: "plane", name: "Plane001", color: "#1a9a70", params: { length: 50, width: 50 } });
    const added = addModifier({ ...newScene(), nodes: [plane] }, "n1", "ffd2");
    // The far top corner of the 2x2x2 lattice, lifted 600 units above a Plane whose lattice is half a unit deep.
    const scene = moveLatticePoints(added.scene, "n1", added.modifierId!, [7], new Matrix4().makeTranslation(0, 0, 600));
    expect(await reopened(scene)).toBe("opened");
  });
});

describe("fields of a newer release on a known kind of modifier", () => {
  const read = (modifier: Record<string, unknown>) => nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", modifiers: [{ id: "m1", kind: "bend", ...modifier }] });

  it("are kept as they came, as a map on a Bend is, and written again", () => {
    for (const field of [{ map: { type: "noise" } }, { lattice: { points: 3 } }, { channels: [{ axis: "x" }] }]) {
      const node = read(field) as GeometryNode;
      expect((node.modifiers[0] as Modifier).extra).toEqual(field);
      expect((nodeToJson(node).modifiers as Record<string, unknown>[])[0]).toMatchObject(field);
    }
  });
});
