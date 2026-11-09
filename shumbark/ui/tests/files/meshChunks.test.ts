// @vitest-environment node
import { describe, expect, it } from "vitest";
import { ComputeClient } from "../../src/platform/compute/client";
import { type MeshNode, type PrimitiveNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { buildPrimitive } from "../../src/geometry/objects/primitives";
import { readContainer } from "../../src/files/scene/chunks";
import { decodeMeshRecords, encodeMeshRecords, groupMeshRecords, MESH_CHUNK } from "../../src/files/scene/meshes";
import { FLAG_ANCILLARY, FLAG_COPY_SAFE } from "../../src/files/scene/payload";
import { sceneDescription } from "../../src/changes/description";
import { decodeSceneFile, encodeSceneFile } from "../../src/files/scene/sceneFile";

const compute = new ComputeClient();
const cube = buildPrimitive("box", { length: 10, width: 10, height: 10, length_segments: 1, width_segments: 1, height_segments: 1 });
const meshNode = (id: string, mesh = cube): MeshNode => {
  const base = nodeFromJson({ id, kind: "box", name: `Mesh${id}`, color: "#1a9a70" }) as PrimitiveNode;
  return { type: "mesh", id, name: base.name, mesh, transform: base.transform, color: base.color, hidden: false, frozen: false, modifiers: [], extra: {} };
};

describe("editable meshes in files", () => {
  it("round-trip through MESH chunks that older releases keep", async () => {
    const scene: Scene = { ...newScene(), nodes: [meshNode("n1"), meshNode("n2"), meshNode("n3", buildPrimitive("teapot", { radius: 5, segments: 2, smooth: true }))] };
    const file = await encodeSceneFile(scene, [], compute);
    const chunks = (await readContainer(file)).chunks;
    expect(chunks.map((chunk) => chunk.id)).toEqual(["SCNE", MESH_CHUNK]);
    expect(chunks[1]!.flags & (FLAG_ANCILLARY | FLAG_COPY_SAFE)).toBe(FLAG_ANCILLARY | FLAG_COPY_SAFE);
    const opened = (await decodeSceneFile(file, compute)).scene;
    expect(opened).toEqual(scene);
    // Copies that shared one mesh share it again after opening.
    const [first, second] = opened.nodes as MeshNode[];
    expect(first!.mesh).toBe(second!.mesh);
    expect(JSON.parse(sceneDescription(scene, 0)).objects[0]).toMatchObject({ mesh: { vertices: 8, faces: 6 } });
  });

  it("split large mesh sets across chunks and refuse malformed records", () => {
    expect(groupMeshRecords([["a", cube], ["b", cube], ["c", cube]], 600).map((group) => group.map(([key]) => key))).toEqual([["a", "b"], ["c"]]);
    const good = encodeMeshRecords([["a", cube]]);
    const meshes = new Map();
    decodeMeshRecords(good, meshes);
    // MESH records hold no material IDs (the node keeps them, see nodes.ts), so the box comes back without its 1 to 6.
    const { materialIds: _, ...plain } = cube;
    expect(meshes.get("a")).toEqual(plain);
    const broken = good.slice();
    // The first corner of the first face, just after the key, counts and positions, now points past the vertices.
    new DataView(broken.buffer).setUint32(4 + 4 + 16 + 8 * 12 + 7 * 4, 99, true);
    expect(() => decodeMeshRecords(broken, new Map())).toThrow(/does not have/);
    expect(() => decodeMeshRecords(good.slice(0, good.length - 4), new Map())).toThrow(/ends early/);
    const twice = new Map();
    decodeMeshRecords(good, twice);
    expect(() => decodeMeshRecords(good, twice)).toThrow(/share a key/);
  });
});
