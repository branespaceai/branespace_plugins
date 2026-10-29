// @vitest-environment node
import { Matrix4, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { MATERIAL_PARAMS } from "../../src/document/materials";
import { type CameraNode, type MeshNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { gatherExport } from "../../src/files/exchange/formats";
import { MeshAssembler, placeModel, VertexWelder, type ImportedMesh, type ImportedModel } from "../../src/files/exchange/model";
import { readObj, writeObj } from "../../src/files/exchange/obj";
import { isBinaryStl, readStl, writeStl } from "../../src/files/exchange/stl";
import { defaults } from "../../src/geometry/objects/params";
import { faceCount, signedVolume, vertexCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";

const CUBE = `# a cube of quads
mtllib cube.mtl
o Cube
v -1 -1 -1
v 1 -1 -1
v 1 1 -1
v -1 1 -1
v -1 -1 1
v 1 -1 1
v 1 1 \\
  1
v -1 1 1
vn 0 0 -1
s 1
f 1//1 4//1 3//1 2//1
f 5 6 7 8
s off
f 1/1 2/2 6/3 5/4
f 2 3 7 6
f -5 -1 -2 -6
f 4 1 5 8
`;
const point = (mesh: PolyMesh, vertex: number) => Array.from(mesh.positions.subarray(vertex * 3, vertex * 3 + 3));
const box = (id: string, extra: Record<string, unknown> = {}) => nodeFromJson({ id, kind: "box", name: `Box ${id}`, color: "#1a9a70", params: { length: 10, width: 20, height: 30 }, ...extra });
const sceneOf = (...nodes: Scene["nodes"]): Scene => ({ ...newScene(), nodes });

describe("OBJ", () => {
  it("reads polygons as polygons, with smoothing groups, relative indices and continued lines", () => {
    const model = readObj(CUBE, "cube");
    expect([model.format, model.up, model.objects.length]).toEqual(["OBJ", "y", 1]);
    const cube = model.objects[0]!;
    expect(cube.kind === "mesh" && [cube.name, vertexCount(cube.mesh), faceCount(cube.mesh)]).toEqual(["Cube", 8, 6]);
    if (cube.kind !== "mesh") return;
    expect(Array.from(cube.mesh.smoothing)).toEqual([1, 1, 0, 0, 0, 0]);
    expect(point(cube.mesh, 6)).toEqual([1, 1, 1]);
    expect(signedVolume(cube.mesh)).toBeCloseTo(8, 5);
    expect(model.notes).toEqual([expect.stringMatching(/Materials were left out/)]);
  });

  it("splits by group when a file has no objects, joins a returning name, and smooths by normals without s lines", () => {
    const text = "v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nvn 0 0 1\nvn 0.6 0.6 0.5\ng Left\nf 1//1 2//1 3//1\ng Right\nf 1//2 2//2 4//1\ng Left\nf 2 3 4\n";
    const model = readObj(text, "file");
    expect(model.objects.map((object) => object.name)).toEqual(["Left", "Right"]);
    const [left, right] = model.objects as readonly ImportedMesh[] as [ImportedMesh, ImportedMesh];
    expect([faceCount(left.mesh), faceCount(right.mesh)]).toEqual([2, 1]);
    // The first face's normals follow it, so it is flat; the second's bend away, so it is smooth.
    expect([left.mesh.smoothing[0], right.mesh.smoothing[0]]).toEqual([0, 1]);
    expect(readObj("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", "Lonely").objects[0]!.name).toBe("Lonely");
  });

  it("refuses what it cannot read, naming the line", () => {
    expect(() => readObj("v 0 0\n", "x")).toThrow(/Line 1: a coordinate/);
    expect(() => readObj("v 0 0 0\nf 1 2 -5\n", "x")).toThrow(/Line 2: a face refers to vertex -5/);
    expect(() => readObj("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 9\n", "x")).toThrow(/refers to vertex 9/);
    expect(() => readObj("# nothing\nv 0 0 0\n", "x")).toThrow(/no polygons/);
  });

  it("writes objects in scene space with normals, Y up by default, and reads back to the same shape", () => {
    const scene = sceneOf(box("n1", { transform: { position: [100, 0, 0], rotation: [0, 0, 90] } }), box("n2", { hidden: true }));
    const exported = gatherExport(scene, { generator: "Shumbark test" });
    expect(exported.meshes.length).toBe(1);
    const text = writeObj(exported, "z").join("");
    expect(text).toMatch(/^# Shumbark test\n/);
    expect(text).toContain("o Box n1\n");
    const back = readObj(text, "x").objects[0]!;
    if (back.kind !== "mesh") throw new Error("not a mesh");
    const xs = Array.from({ length: vertexCount(back.mesh) }, (_, vertex) => back.mesh.positions[vertex * 3]!);
    // A quarter turn about Z puts the box's 10-unit length along X, about x = 100.
    expect([Math.min(...xs), Math.max(...xs)]).toEqual([95, 105]);
    const upright = placeModel(newScene(), readObj(writeObj(exported, "y").join(""), "x"), { up: "y", scale: 1 });
    const placed = upright.scene.nodes[0] as MeshNode;
    expect(placed.transform.rotation).toEqual([0, 0, 0]);
    expect(Math.max(...Array.from({ length: vertexCount(placed.mesh) }, (_, vertex) => placed.mesh.positions[vertex * 3 + 2]!))).toBeCloseTo(30, 5);
  });
});

describe("STL", () => {
  it("writes binary triangles that read back welded into one closed mesh", () => {
    const blob = writeStl(gatherExport(sceneOf(box("n1")), { generator: "Shumbark test" }));
    return blob.arrayBuffer().then((buffer) => {
      const bytes = new Uint8Array(buffer);
      expect([isBinaryStl(bytes), bytes.length, new TextDecoder().decode(bytes.subarray(0, 5))]).toEqual([true, 84 + 12 * 50, "Shumb"]);
      const model = readStl(bytes, "box");
      const mesh = (model.objects[0] as { mesh: PolyMesh }).mesh;
      expect([model.up, vertexCount(mesh), faceCount(mesh)]).toEqual(["z", 8, 12]);
      expect(signedVolume(mesh)).toBeCloseTo(10 * 20 * 30, 3);
    });
  });

  it("reads text STL with one object per solid and polygon loops", () => {
    const text = `solid first
facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 1 0 0
vertex 1 1 0
vertex 0 1 0
endloop
endfacet
endsolid first
solid
facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 1 0 0
vertex 0 1 0
endloop
endfacet
endsolid`;
    const model = readStl(new TextEncoder().encode(text), "file");
    expect(model.objects.map((object) => [object.name, object.kind === "mesh" && faceCount(object.mesh)])).toEqual([["first", 1], ["file", 1]]);
    expect(() => readStl(new TextEncoder().encode("hello"), "x")).toThrow(/neither a binary STL/);
  });
});

describe("placing imported models", () => {
  const triangle = (): PolyMesh => {
    const mesh = new MeshAssembler("t");
    mesh.vertex(0, 0, 0); mesh.vertex(1, 0, 0); mesh.vertex(0, 1, 0);
    mesh.face([0, 1, 2], 3, 0);
    return mesh.build();
  };
  const model = (objects: ImportedModel["objects"], materials: ImportedModel["materials"] = []): ImportedModel =>
    ({ format: "test", objects, materials, up: "y", notes: [] });

  it("keeps a transform the file has, bakes shear into the vertices, and turns mirrored faces back out", () => {
    const moved = new Matrix4().makeTranslation(5, 0, 0).multiply(new Matrix4().makeRotationY(Math.PI / 2));
    const sheared = new Matrix4().set(1, 1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1);
    const mirrored = new Matrix4().makeScale(-1, 1, 1);
    const { scene, ids } = placeModel(newScene(), model([
      { kind: "mesh", name: "Kept", mesh: triangle(), matrix: moved },
      { kind: "mesh", name: "Sheared", mesh: triangle(), matrix: sheared },
      { kind: "mesh", name: "Mirrored", mesh: triangle(), matrix: mirrored },
    ]), { up: "y", scale: 2 });
    const [kept, sheared2, mirror] = scene.nodes as MeshNode[];
    expect(ids).toEqual(["n1", "n2", "n3"]);
    // Y up turns (5, 0, 0) into (5, 0, 0) and doubles it; the rotation about Y becomes one about Z.
    expect(kept!.transform).toEqual({ position: [10, 0, 0], rotation: [90, 0, 90], scale: [2, 2, 2] });
    expect(sheared2!.transform.rotation).toEqual([0, 0, 0]);
    expect(point(sheared2!.mesh, 2)).toEqual([2, 0, 2]);
    // A mirror keeps its transform (a negative scale), so the mesh is untouched.
    expect(mirror!.transform.scale[0]).toBe(-2);
  });

  it("adds the materials objects wear and aims cameras without a target distance at the imported geometry", () => {
    const camera = new Matrix4().makeTranslation(0, 0, 50);
    const { scene } = placeModel({ ...newScene(), materials: [{ id: "mat1", name: "Old", params: defaults(MATERIAL_PARAMS), extraParams: {}, extra: {} }] }, model([
      { kind: "mesh", name: "\u0007 Painted\n", mesh: triangle(), material: 1 },
      { kind: "camera", name: "", params: { fov: 60 }, matrix: camera },
    ], [{ name: "Unused", params: {} }, { name: "Red", params: { diffuse: "#ff0000", glossiness: 250 } }]), { up: "z", scale: 1 });
    expect(scene.materials.map((material) => [material.id, material.name, material.params.diffuse, material.params.glossiness])).toEqual([
      ["mat1", "Old", "#969696", 30], ["mat2", "Red", "#ff0000", 100],
    ]);
    const [painted, view] = scene.nodes as [MeshNode, CameraNode];
    expect([painted.name, painted.material, view.name]).toEqual(["Painted", "mat2", "Camera001"]);
    expect(view.params.target_distance).toBeCloseTo(new Vector3(0, 0, 50).distanceTo(new Vector3(0.5, 0.5, 0)), 6);
    expect(() => placeModel(newScene(), model([]), { up: "z", scale: 0 })).toThrow(/scale must be/);
  });

  it("welds exactly equal positions only, also past the welder's first table", () => {
    const mesh = new MeshAssembler("w");
    const welder = new VertexWelder(mesh);
    expect([welder.index(0, 0, 0), welder.index(-0, 0, 0), welder.index(1e-9, 0, 0)]).toEqual([0, 0, 1]);
    for (let index = 0; index < 3000; index += 1) welder.index(index, index * 2, 0.5);
    expect([welder.index(1234, 2468, 0.5), mesh.vertices]).toEqual([1236, 3002]);
    expect(mesh.face([0, 0, 1], 3, 0)).toBe(false);
  });
});
