// @vitest-environment node
import { Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { assignMaterial } from "../../src/document/edits";
import { MATERIAL_PARAMS } from "../../src/document/materials";
import { nodeMesh } from "../../src/document/evaluate";
import { type CameraNode, type DummyNode, type GeometryNode, type LightNode, type MeshNode, type SceneNode } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, type Scene } from "../../src/document/scene";
import { rotationQuaternion } from "../../src/document/transforms";
import { detectFormat, exportBlob, exportText, gatherExport, readModel } from "../../src/files/exchange/formats";
import { readGltf } from "../../src/files/exchange/gltf";
import { placeModel, type ImportedMesh } from "../../src/files/exchange/model";
import { read3ds } from "../../src/files/exchange/tds";
import { defaults } from "../../src/geometry/objects/params";
import { faceCount, meshBounds, vertexCount, type PolyMesh } from "../../src/geometry/mesh/polymesh";
import { geometryMatrix } from "../../src/hierarchy/links";
import { addSkin, addSkinBone, setEnvelope } from "../../src/hierarchy/skin";
import { shownMesh } from "../../src/hierarchy/world";
import { sceneAt } from "../../src/document/animation";

const red = { id: "mat1", name: "Red Lacquer", params: { ...defaults(MATERIAL_PARAMS), diffuse: "#c83c28", glossiness: 60, metalness: 20, opacity: 50 }, extraParams: {}, extra: {} };
const studio = (): Scene => {
  const nodes = [
    nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { length: 10, width: 20, height: 30 }, transform: { position: [5, -3, 2], rotation: [10, 20, 30], scale: [1, 2, 1] } }),
    nodeFromJson({ id: "n2", kind: "sphere", name: "Sphere001", color: "#3c73c8", params: { radius: 8 }, transform: { position: [-20, 0, 0] } }),
    nodeFromJson({ id: "n3", kind: "camera", name: "Camera001", params: { fov: 50, target_distance: 120 }, transform: { position: [0, -100, 40], rotation: [70, 0, 0] } }),
    nodeFromJson({ id: "n4", kind: "omni_light", name: "Omni001" }),
  ];
  return { ...assignMaterial({ ...newScene(), nodes }, ["n1"], red), render: { ...newScene().render, width: 800, height: 400 } };
};
const bytesOf = async (blob: Blob) => new Uint8Array(await blob.arrayBuffer());
const close = (a: readonly number[], b: readonly number[], digits = 5) => a.forEach((value, index) => expect(value).toBeCloseTo(b[index]!, digits));

describe("glTF", () => {
  it("round-trips objects, their transforms, materials and cameras through .glb", async () => {
    const scene = studio();
    const bytes = await bytesOf(exportBlob(gatherExport(scene, { generator: "Shumbark test" }), "glb", "y"));
    expect(detectFormat("anything.bin", bytes)).toBe("glb");
    const model = readGltf(bytes, "file");
    expect(model.objects.map((object) => [object.kind, object.name])).toEqual([["mesh", "Box001"], ["mesh", "Sphere001"], ["camera", "Camera001"]]);
    const placed = placeModel(newScene(), model, { up: model.up, scale: 1 }).scene;
    const [box, sphere, camera] = placed.nodes as [MeshNode, MeshNode, CameraNode];
    close(box.transform.position, [5, -3, 2]);
    close(box.transform.scale, [1, 2, 1]);
    const turn = (rotation: readonly [number, number, number]) => rotationQuaternion(rotation).toArray();
    close(turn(box.transform.rotation), turn([10, 20, 30]));
    expect([vertexCount(box.mesh), faceCount(box.mesh), faceCount(sphere.mesh)]).toEqual([8, 12, faceCount(sphere.mesh)]);
    const material = placed.materials.find((item) => item.id === box.material)!;
    expect([material.name, material.params.diffuse, material.params.opacity]).toEqual(["Red Lacquer", "#c83c28", 50]);
    close([material.params.glossiness as number, material.params.metalness as number], [60, 20], 4);
    // An object without a material exports one named after its wire colour, which comes back as the wire colour.
    expect([sphere.material, sphere.color, placed.materials.length]).toEqual([undefined, 0x3c73c8, 1]);
    close(camera.transform.position, [0, -100, 40]);
    close(turn(camera.transform.rotation), turn([70, 0, 0]));
    expect(camera.params.fov).toBeCloseTo(50, 4);
  });

  it("writes .gltf text with embedded data that reads back, and leaves out what it cannot keep", async () => {
    const text = exportText(gatherExport(studio(), { generator: "Shumbark test" }), "gltf", "y");
    const json = JSON.parse(text!);
    expect(json.asset).toEqual({ version: "2.0", generator: "Shumbark test" });
    expect(json.buffers[0].uri).toMatch(/^data:application\/octet-stream;base64,/);
    expect(json.nodes[0].rotation).toEqual([-Math.SQRT1_2, 0, 0, Math.SQRT1_2]);
    const back = readGltf(new TextEncoder().encode(text), "file");
    expect(back.objects.length).toBe(3);
    expect(exportText(gatherExport(studio(), { generator: "x" }), "glb", "y")).toBeUndefined();
  });

  it("carries how objects move over the time segment, and skins with their bones and weights, there and back", async () => {
    const bar = nodeFromJson({ id: "n4", kind: "box", name: "Bar", color: "#1a9a70", params: { width: 40, length: 10, height: 10, width_segments: 8 } });
    let stored: Scene = { ...newScene(), time: { ...newScene().time, start: 0, end: 10 }, nodes: [
      nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", animation: {
        position: [[0, [0, 0, 0], { in: "linear", out: "linear" }], [10, [100, 0, 0], { in: "linear", out: "linear" }]], rotation: [[0, [0, 0, 0]], [10, [0, 0, 90]]] } }),
      nodeFromJson({ id: "n2", kind: "bone", name: "Bone001", params: { length: 20 }, transform: { position: [-20, 0, 5] } }),
      nodeFromJson({ id: "n3", kind: "bone", name: "Bone002", params: { length: 20 }, parent: "n2", transform: { position: [20, 0, 0] },
        animation: { rotation: [[0, [0, 0, 0]], [10, [0, 0, 90]]] } }),
      bar,
    ] };
    stored = setEnvelope(addSkinBone(addSkinBone(addSkin(stored, "n4"), "n4", "n2"), "n4", "n3"), "n4", 2, 30);
    const bytes = await bytesOf(exportBlob(gatherExport(sceneAt(stored, 0), { generator: "test", stored }), "glb", "y"));
    const view = new DataView(bytes.buffer, bytes.byteOffset);
    const json = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + view.getUint32(12, true))));
    const channels = json.animations[0].channels.map((channel: { target: { node: number; path: string } }) => `${json.nodes[channel.target.node].name}/${channel.target.path}`);
    expect(channels).toEqual(expect.arrayContaining(["Box001/translation", "Box001/rotation", "Bone002/rotation"]));
    expect(json.accessors[json.animations[0].samplers[0].input].count).toBe(11);
    // The skinned bar stands at the top with its own node, both bones and four weights a vertex.
    const skinned = json.nodes.find((node: { skin?: number }) => node.skin !== undefined);
    expect([json.scenes[0].nodes.includes(json.nodes.indexOf(skinned)), json.skins[0].joints.map((joint: number) => json.nodes[joint].name)]).toEqual([true, ["Bone001", "Bone002"]]);
    expect(Object.keys(json.meshes[skinned.mesh].primitives[0].attributes)).toEqual(["POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0"]);
    // Back in: the box keyed to where it moves, the bar bending with the bones as the original did.
    const model = readGltf(bytes, "file");
    expect(model.notes.filter((note) => /animation|skin/i.test(note))).toEqual([]);
    const placed = placeModel({ ...newScene(), time: stored.time }, model, { up: model.up, scale: 1 }).scene;
    const box = placed.nodes.find((node) => node.name === "Box001")!;
    close([5, 10].flatMap((frame) => (sceneAt(placed, frame).nodes.find((node) => node.id === box.id) as GeometryNode).transform.position), [50, 0, 0, 100, 0, 0], 3);
    const back = placed.nodes.find((node): node is MeshNode => node.type === "mesh" && node.skin !== undefined)!;
    expect([back.skin!.bones.length, back.skin!.weights?.amounts.length]).toEqual([2, (back.mesh.positions.length / 3) * 4]);
    /** The box round the mesh as it stands in the world at frame 10. */
    const bounds = (scene: Scene, id: string) => {
      const at = sceneAt(scene, 10), node = at.nodes.find((item) => item.id === id) as GeometryNode;
      const shown = shownMesh(at, node)!, matrix = geometryMatrix(at, id), low = [Infinity, Infinity, Infinity], high = [-Infinity, -Infinity, -Infinity];
      for (let vertex = 0; vertex < shown.positions.length / 3; vertex += 1) {
        new Vector3().fromArray(shown.positions, vertex * 3).applyMatrix4(matrix).toArray().forEach((value, axis) => { low[axis] = Math.min(low[axis]!, value); high[axis] = Math.max(high[axis]!, value); });
      }
      return [...low, ...high];
    };
    close(bounds(placed, back.id), bounds(stored, "n4"), 1);
  });

  it("keeps the tree: links, dummies, groups and pivots apart from their geometry come back where they stood", () => {
    const nodes: SceneNode[] = [
      nodeFromJson({ id: "n1", kind: "dummy", name: "Rig", params: { size: 10 }, transform: { position: [0, 0, 20], rotation: [0, 0, 45] } }),
      nodeFromJson({ id: "n2", kind: "box", name: "Arm", color: "#1a9a70", params: { length: 4, width: 30, height: 4 }, parent: "n1",
        transform: { position: [10, 0, 0], scale: [2, 1, 1] }, offset: { position: [0, 0, 5] } }),
      nodeFromJson({ id: "n3", kind: "group", name: "Group001", parent: "n2", transform: { position: [0, 15, 0] } }),
      nodeFromJson({ id: "n4", kind: "sphere", name: "Hand", color: "#3c73c8", params: { radius: 3 }, parent: "n3" }),
    ];
    const scene: Scene = { ...newScene(), nodes };
    const json = JSON.parse(exportText(gatherExport(scene, { generator: "Shumbark test" }), "gltf", "y")!);
    expect(json.nodes.map((node: { name: string; children?: number[] }) => [node.name, node.children ?? []])).toEqual([
      ["Untitled", [1]], ["Rig", [2]], ["Arm", [3]], ["Group001", [4]], ["Hand", []],
    ]);
    const model = readGltf(new TextEncoder().encode(JSON.stringify(json)), "file");
    expect(model.objects.map((object) => [object.kind, object.name, object.parent])).toEqual([
      ["dummy", "Rig", undefined], ["mesh", "Arm", 0], ["dummy", "Group001", 1], ["mesh", "Hand", 2],
    ]);
    const placed = placeModel(newScene(), model, { up: model.up, scale: 1 }).scene;
    const [rig, arm, group, hand] = placed.nodes as [DummyNode, MeshNode, DummyNode, MeshNode];
    expect([arm.parent, group.parent, hand.parent]).toEqual([rig.id, arm.id, group.id]);
    // Each mesh's geometry stands where it stood, the moved pivot's offset written into its vertices.
    const middle = (target: Scene, id: string, mesh: PolyMesh) => {
      const { min, max } = meshBounds(mesh);
      return new Vector3((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2).applyMatrix4(geometryMatrix(target, id)).toArray();
    };
    close(middle(placed, arm.id, arm.mesh), middle(scene, "n2", nodeMesh(scene.nodes[1] as GeometryNode)));
    close(middle(placed, hand.id, hand.mesh), middle(scene, "n4", nodeMesh(scene.nodes[3] as GeometryNode)));
    // Exporting a child without its parent puts it where it stands in the world.
    const alone = gatherExport(scene, { generator: "x", only: new Set(["n4"]) });
    expect(alone.nodes.map((node) => [node.name, node.parent])).toEqual([["Hand", undefined]]);
  });

  it("reads a glTF node with several primitives as a dummy holding one object for each", () => {
    const positions = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]);
    const uri = `data:application/octet-stream;base64,${Buffer.from(positions.buffer).toString("base64")}`;
    const model = readGltf(new TextEncoder().encode(JSON.stringify({
      asset: { version: "2.0" }, buffers: [{ byteLength: 36, uri }], bufferViews: [{ buffer: 0, byteLength: 36 }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 3, type: "VEC3" }],
      meshes: [{ name: "Chair", primitives: [{ attributes: { POSITION: 0 } }, { attributes: { POSITION: 0 } }] }],
      nodes: [{ name: "Chair", mesh: 0 }], scenes: [{ nodes: [0] }],
    })), "file");
    expect(model.objects.map((object) => [object.kind, object.name, object.parent])).toEqual([["dummy", "Chair", undefined], ["mesh", "Chair 1", 0], ["mesh", "Chair 2", 0]]);
  });

  it("shares one mesh between instances, reads strips and fans, and refuses what it cannot reach", () => {
    const positions = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0]);
    const uri = `data:application/octet-stream;base64,${Buffer.from(positions.buffer).toString("base64")}`;
    const base = {
      asset: { version: "2.0" }, buffers: [{ byteLength: 48, uri }], bufferViews: [{ buffer: 0, byteLength: 48 }],
      accessors: [{ bufferView: 0, componentType: 5126, count: 4, type: "VEC3" }],
    };
    const file = (extra: object) => new TextEncoder().encode(JSON.stringify({ ...base, ...extra }));
    const instanced = readGltf(file({
      meshes: [{ primitives: [{ attributes: { POSITION: 0 }, mode: 5 }] }],
      nodes: [{ mesh: 0, name: "A" }, { mesh: 0, name: "B", translation: [3, 0, 0] }], scenes: [{ nodes: [0, 1] }],
    }), "file");
    const [a, b] = instanced.objects as [ImportedMesh, ImportedMesh];
    expect([a.mesh === b.mesh, faceCount(a.mesh), vertexCount(a.mesh)]).toEqual([true, 2, 4]);
    const fan = readGltf(file({ meshes: [{ name: "Fan", primitives: [{ attributes: { POSITION: 0 }, mode: 6 }] }], nodes: [{ mesh: 0 }] }), "file");
    expect([fan.objects[0]!.name, faceCount((fan.objects[0] as ImportedMesh).mesh)]).toEqual(["Fan", 2]);
    expect(() => readGltf(file({ buffers: [{ byteLength: 48, uri: "scene.bin" }], meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }], nodes: [{ mesh: 0 }] }), "f"))
      .toThrow(/scene\.bin, a separate file/);
    expect(() => readGltf(file({ extensionsRequired: ["KHR_draco_mesh_compression"] }), "f")).toThrow(/needs KHR_draco_mesh_compression/);
    expect(() => readGltf(file({ accessors: [{ bufferView: 0, componentType: 5126, count: 5, type: "VEC3" }], meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }], nodes: [{ mesh: 0 }] }), "f"))
      .toThrow(/reach past the end/);
    expect(() => readGltf(file({ nodes: [{ children: [1] }, { children: [0] }], scenes: [{ nodes: [0] }] }), "f")).toThrow(/loop/);
    expect(() => readGltf(file({ asset: { version: "1.0" } }), "f")).toThrow(/Only glTF 2.0/);
  });
});

/** A .3ds chunk: id, length (with the six-byte header), then the parts. */
const chunk = (id: number, ...parts: Uint8Array[]): Uint8Array => {
  const length = 6 + parts.reduce((total, part) => total + part.length, 0);
  const out = new Uint8Array(length);
  const view = new DataView(out.buffer);
  view.setUint16(0, id, true);
  view.setUint32(2, length, true);
  let at = 6;
  for (const part of parts) { out.set(part, at); at += part.length; }
  return out;
};
const text = (value: string) => new Uint8Array([...new TextEncoder().encode(value), 0]);
const floats = (...values: number[]) => new Uint8Array(new Float32Array(values).buffer);
const u16 = (...values: number[]) => new Uint8Array(new Uint16Array(values).buffer);
const u32 = (...values: number[]) => new Uint8Array(new Uint32Array(values).buffer);
const percent = (value: number) => chunk(0x0030, u16(value));

describe(".3ds", () => {
  const file = () => chunk(0x4d4d, chunk(0x3d3d,
    chunk(0xafff, chunk(0xa000, text("Brass")), chunk(0xa020, chunk(0x0011, new Uint8Array([200, 150, 40]))),
      chunk(0xa040, percent(70)), chunk(0xa041, percent(40)), chunk(0xa050, percent(25))),
    chunk(0x4000, text("Plate"), chunk(0x4100,
      chunk(0x4110, u16(4), floats(10, 0, 0, 12, 0, 0, 12, 2, 0, 10, 2, 0)),
      chunk(0x4120, u16(2), u16(0, 1, 2, 7, 0, 2, 3, 7), chunk(0x4130, text("Brass"), u16(2), u16(0, 1)), chunk(0x4150, u32(1, 1))),
      chunk(0x4160, floats(1, 0, 0, 0, 1, 0, 0, 0, 1, 10, 0, 0)))),
    chunk(0x4000, text("Spot01"), chunk(0x4600, floats(0, 0, 100), chunk(0x0010, floats(1, 0.5, 0)), chunk(0x4610, floats(0, 50, 0, 30, 40)))),
    chunk(0x4000, text("Camera01"), chunk(0x4700, floats(0, -100, 0, 0, 0, 0, 0, 43.456))),
  ));

  it("reads meshes with their local frames, materials, lights and cameras", () => {
    const bytes = file();
    expect(detectFormat("scene.3ds", bytes)).toBe("3ds");
    const model = read3ds(bytes, "scene");
    expect([model.up, model.objects.map((object) => [object.kind, object.name])]).toEqual(["z", [["mesh", "Plate"], ["light", "Spot01"], ["camera", "Camera01"]]]);
    const plate = model.objects[0] as ImportedMesh;
    // World-space vertices come back in the object's own space, its frame standing at x = 10.
    expect(Array.from(plate.mesh.positions.subarray(0, 6))).toEqual([0, 0, 0, 2, 0, 0]);
    expect([Array.from(plate.mesh.smoothing), plate.material]).toEqual([[1, 1], 0]);
    expect(model.materials[0]).toEqual({ name: "Brass", params: { diffuse: "#c89628", glossiness: 70, specular_level: 40, opacity: 75 } });
    const { scene } = placeModel(newScene(), model, { up: "z", scale: 1 });
    const [mesh, spot, camera] = scene.nodes as [MeshNode, LightNode, CameraNode];
    expect(mesh.transform.position).toEqual([10, 0, 0]);
    expect([spot.kind, spot.params.color, spot.params.hotspot, spot.params.falloff]).toEqual(["spot", "#ff8000", 30, 40]);
    // The spot shines from (0, 0, 100) towards (0, 50, 0).
    const shine = new Vector3(0, 0, -1).applyQuaternion(rotationQuaternion(spot.transform.rotation));
    close(shine.toArray(), new Vector3(0, 50, -100).normalize().toArray());
    expect(camera.params.fov).toBeCloseTo(45, 2);
    expect(camera.params.target_distance).toBeCloseTo(100, 6);
    close(new Vector3(0, 0, -1).applyQuaternion(rotationQuaternion(camera.transform.rotation)).toArray(), [0, 1, 0]);
  });

  it("refuses damaged files", () => {
    const bytes = file();
    expect(() => read3ds(bytes.subarray(0, bytes.length - 10), "x")).toThrow(/not a \.3ds file|cut short/);
    const broken = chunk(0x4d4d, chunk(0x3d3d, chunk(0x4000, text("Bad"), chunk(0x4100, chunk(0x4110, u16(1), floats(0, 0, 0)), chunk(0x4120, u16(1), u16(0, 1, 2, 0))))));
    expect(() => read3ds(broken, "x")).toThrow(/refers to a vertex/);
  });
});

describe("formats", () => {
  it("tells formats apart by signature, name and text, and refuses the rest", () => {
    const encode = (value: string) => new TextEncoder().encode(value);
    expect([detectFormat("a.obj", encode("v 0 0 0")), detectFormat("noname", encode("# exported\nv 1 2 3")), detectFormat("x", encode("{\"asset\":{}}")),
      detectFormat("x", encode("solid part\n")), detectFormat("x", encode("hello"))]).toEqual(["obj", "obj", "gltf", "stl", undefined]);
    expect(() => readModel("photo.jpg", new Uint8Array([0xff, 0xd8, 0xff]))).toThrow(/not one of the formats/);
    expect(() => readModel("empty.obj", new Uint8Array())).toThrow(/empty/);
  });

  it("export the shown objects, or only the shown selected ones", () => {
    const scene = studio();
    const hidden: Scene = { ...scene, nodes: scene.nodes.map((node) => (node.id === "n2" ? { ...node, hidden: true } as typeof node : node)) };
    expect(gatherExport(hidden, { generator: "x" }).meshes.map((object) => object.name)).toEqual(["Box001"]);
    const only = gatherExport(scene, { generator: "x", only: new Set(["n2", "n3"]) });
    expect([only.meshes.map((object) => object.name), only.cameras.map((camera) => camera.name), only.aspect]).toEqual([["Sphere001"], ["Camera001"], 2]);
  });
});

