// @vitest-environment node
import { Box3, Vector3 } from "three";
import { describe, expect, it } from "vitest";
import { sceneAt } from "../../src/document/animation";
import { evaluateNode } from "../../src/document/evaluate";
import type { GeometryNode, MeshNode, Modifier } from "../../src/document/nodes";
import { nodeFromJson } from "../../src/document/nodeJson";
import { newScene, sceneFromJson, sceneToJson, type Scene } from "../../src/document/scene";
import { setModifierParam, setMorphChannel } from "../../src/document/stack";
import { exportText, gatherExport, MAX_EXPORT_FRAMES } from "../../src/files/exchange/formats";
import { readGltf } from "../../src/files/exchange/gltf";
import { placeModel } from "../../src/files/exchange/model";
import type { PolyMesh } from "../../src/geometry/mesh/polymesh";
import { geometryMatrix, worldMatrix } from "../../src/hierarchy/links";
import { shownMesh } from "../../src/hierarchy/world";

type Json = Record<string, unknown>;

/** A .gltf file with its data embedded, built from arrays. */
class Kit {
  readonly chunks: Uint8Array[] = [];
  length = 0;
  readonly bufferViews: Json[] = [];
  readonly accessors: Json[] = [];
  add(data: Float32Array | Uint16Array, type: string, componentType: number, extra: Json = {}): number {
    const pad = (4 - (this.length % 4)) % 4;
    if (pad) { this.chunks.push(new Uint8Array(pad)); this.length += pad; }
    const bytes = new Uint8Array(data.buffer, data.byteOffset, data.byteLength);
    this.bufferViews.push({ buffer: 0, byteOffset: this.length, byteLength: bytes.byteLength });
    this.chunks.push(bytes);
    this.length += bytes.byteLength;
    const size = { SCALAR: 1, VEC3: 3, VEC4: 4, MAT4: 16 }[type]!;
    this.accessors.push({ bufferView: this.bufferViews.length - 1, componentType, count: data.length / size, type, ...extra });
    return this.accessors.length - 1;
  }
  floats(values: number[], type: string, extra: Json = {}): number { return this.add(new Float32Array(values), type, 5126, extra); }
  /** A triangle's positions. */
  triangle(): number { return this.floats([0, 0, 0, 1, 0, 0, 0, 1, 0], "VEC3", { min: [0, 0, 0], max: [1, 1, 0] }); }
  json(rest: Json): Json {
    const bin = new Uint8Array(this.length);
    let at = 0;
    for (const chunk of this.chunks) { bin.set(chunk, at); at += chunk.byteLength; }
    let text = "";
    for (const byte of bin) text += String.fromCharCode(byte);
    return { asset: { version: "2.0" }, buffers: [{ byteLength: this.length, uri: `data:application/octet-stream;base64,${btoa(text)}` }], bufferViews: this.bufferViews, accessors: this.accessors, ...rest };
  }
  bytes(rest: Json): Uint8Array { return new TextEncoder().encode(JSON.stringify(this.json(rest))); }
}

const placed = (bytes: Uint8Array, scene: Scene = newScene()) => {
  const model = readGltf(bytes, "test");
  return { model, scene: placeModel(scene, model, { up: "y", scale: 1 }).scene };
};
const at = (scene: Scene, frame: number, name: string) =>
  new Vector3().setFromMatrixPosition(worldMatrix(sceneAt(scene, frame), scene.nodes.find((node) => node.name === name)!.id)).toArray().map((value) => Math.round(value * 1e3) / 1e3 + 0);
/** A file of one triangle node moving by `translation` keys. */
const moving = (times: number[], values: number[], interpolation = "LINEAR", extra: Json = {}) => {
  const kit = new Kit();
  const position = kit.triangle(), input = kit.floats(times, "SCALAR", { min: [times[0]!], max: [Math.fround(times.at(-1)!)] }), output = kit.floats(values, "VEC3");
  return kit.bytes({
    meshes: [{ primitives: [{ attributes: { POSITION: position } }] }], nodes: [{ name: "Mover", mesh: 0, ...extra }], scenes: [{ nodes: [0] }],
    animations: [{ samplers: [{ input, output, interpolation }], channels: [{ sampler: 0, target: { node: 0, path: "translation" } }] }],
  });
};

describe("glTF animation import", () => {
  it("holds a channel that keeps one value where the clip holds it, and poses with a clip of one moment", () => {
    const kit = new Kit();
    const position = kit.triangle(), times = kit.floats([0, 1], "SCALAR", { min: [0], max: [1] });
    const bytes = kit.bytes({
      meshes: [{ primitives: [{ attributes: { POSITION: position } }] }], nodes: [{ name: "Mover", mesh: 0 }, { name: "Held", mesh: 0 }], scenes: [{ nodes: [0, 1] }],
      animations: [{ samplers: [{ input: times, output: kit.floats([0, 0, 0, 10, 0, 0], "VEC3") }, { input: times, output: kit.floats([5, 0, 0, 5, 0, 0], "VEC3") }],
        channels: [{ sampler: 0, target: { node: 0, path: "translation" } }, { sampler: 1, target: { node: 1, path: "translation" } }] }],
    });
    const { scene } = placed(bytes);
    expect([at(scene, 30, "Mover"), at(scene, 0, "Held"), at(scene, 15, "Held"), "animation" in scene.nodes[1]!]).toEqual([[10, 0, 0], [5, 0, 0], [5, 0, 0], false]);
    // One key alone: the pose it gives, and no keys.
    const pose = placed(moving([0], [7, 0, 0])).scene;
    expect([at(pose, 0, "Mover"), "animation" in pose.nodes[0]!]).toEqual([[7, 0, 0], false]);
  });

  it("keys STEP samplers at their own frames, though 32-bit key times fall a little after them", () => {
    const { scene } = placed(moving(Array.from({ length: 11 }, (_, key) => key / 30), Array.from({ length: 11 }, (_, key) => [key, 0, 0]).flat(), "STEP"));
    expect(Array.from({ length: 11 }, (_, frame) => at(scene, frame, "Mover")[0])).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  });

  it("keys from the time segment's start, and a clip longer than the import samples every few frames to its end", () => {
    const scene: Scene = { ...newScene(), time: { ...newScene().time, start: 20, end: 30 } };
    const late = placed(moving([0, 1 / 3], [0, 0, 0, 100, 0, 0]), scene).scene;
    expect([20, 25, 30].map((frame) => at(late, frame, "Mover")[0])).toEqual([0, 50, 100]);
    const long = placed(moving([0, 400], [0, 0, 0, 400, 0, 0])).scene;
    const track = (long.nodes[0] as MeshNode).animation!.position!;
    expect([long.time.end, track.at(-1)!.frame, track.at(-1)!.value[0]]).toEqual([12000, 12000, 400]);
  });

  it("keys a child against its parent as placed, though a camera parent drops its scale", () => {
    const kit = new Kit();
    const position = kit.triangle(), input = kit.floats([0, 1], "SCALAR", { min: [0], max: [1] });
    const bytes = kit.bytes({
      meshes: [{ primitives: [{ attributes: { POSITION: position } }] }], cameras: [{ type: "perspective", perspective: { yfov: 0.8, znear: 0.1 } }],
      nodes: [{ name: "Cam", camera: 0, scale: [2, 2, 2], children: [1] }, { name: "Child", mesh: 0, translation: [1, 0, 0] }], scenes: [{ nodes: [0] }],
      animations: [{ samplers: [{ input, output: kit.floats([0, 0, 0, 10, 0, 0], "VEC3") }, { input, output: kit.floats([1, 0, 0, 2, 0, 0], "VEC3") }],
        channels: [{ sampler: 0, target: { node: 0, path: "translation" } }, { sampler: 1, target: { node: 1, path: "translation" } }] }],
    });
    const { scene } = placed(bytes);
    // In the file the child stands at the camera's x plus twice its own: 2, then 14.
    expect([at(scene, 0, "Child")[0], at(scene, 30, "Child")[0]]).toEqual([2, 14]);
  });

  it("says what it left out, and imports the meshes of a file whose animation it cannot read", () => {
    const matrix = readGltf(moving([0, 1], [0, 0, 0, 10, 0, 0], "LINEAR", { matrix: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] }), "test");
    expect(matrix.notes).toEqual(["The animation of nodes placed by a matrix was left out."]);
    const short = readGltf(moving([0, 1], [0, 0, 0]), "test");
    expect([short.objects.length, short.notes]).toEqual([1, [expect.stringMatching(/^Animation channels the reader could not read were left out/)]]);
  });

  it("stands a joint holding a skinned mesh for itself with a dummy, so the scene opens again after a save", () => {
    const kit = new Kit();
    const position = kit.triangle();
    const joints = kit.add(new Uint16Array([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]), "VEC4", 5123), weights = kit.floats(Array.from({ length: 3 }, () => [1, 0, 0, 0]).flat(), "VEC4");
    // Root at y 2 and Body at y 3: their inverse bind matrices undo that.
    const inverse = kit.floats([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, -2, 0, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, -3, 0, 1], "MAT4");
    const bytes = kit.bytes({
      meshes: [{ primitives: [{ attributes: { POSITION: position, JOINTS_0: joints, WEIGHTS_0: weights } }] }], skins: [{ joints: [0, 1], inverseBindMatrices: inverse }],
      nodes: [{ name: "Root", translation: [0, 2, 0], children: [1] }, { name: "Body", mesh: 0, skin: 0, translation: [0, 1, 0] }], scenes: [{ nodes: [0] }],
    });
    const { scene } = placed(bytes);
    const mesh = scene.nodes.find((node): node is MeshNode => node.type === "mesh")!;
    const body = mesh.skin!.bones[1]!.node;
    expect([body === mesh.id, at(scene, 0, scene.nodes.find((node) => node.id === body)!.name)]).toEqual([false, [0, 0, 3]]);
    // At rest the mesh stands where the file binds it, glTF's (1, 0, 0) at (1, 0, 0) still.
    const shown = shownMesh(scene, mesh)!, matrix = geometryMatrix(scene, mesh.id);
    expect(new Vector3().fromArray(shown.positions, 3).applyMatrix4(matrix).toArray().map((value) => Math.round(value * 1e4) / 1e4 + 0)).toEqual([1, 0, 0]);
    const keys = new Map<PolyMesh, string>(), meshes = new Map<string, PolyMesh>();
    const json = sceneToJson(scene, (polygons) => { if (!keys.has(polygons)) { keys.set(polygons, `k${keys.size}`); meshes.set(keys.get(polygons)!, polygons); } return keys.get(polygons)!; });
    expect(() => sceneFromJson(JSON.parse(JSON.stringify(json)), meshes)).not.toThrow();
  });
});

describe("glTF export", () => {
  /** A box keyed to move along X from 0 to 100 over the time segment. */
  const boxMoving = (start: number, end: number): Scene => ({ ...newScene(), time: { ...newScene().time, start, end }, nodes: [
    nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { width: 10, length: 10, height: 10 },
      animation: { position: [[start, [0, 0, 0], { in: "linear", out: "linear" }], [end, [100, 0, 0], { in: "linear", out: "linear" }]] } }),
  ] });
  const gltf = (stored: Scene) => JSON.parse(exportText(gatherExport(sceneAt(stored, stored.time.start), { generator: "test", stored }), "gltf", "y")!) as Json & { accessors: Json[]; animations: { samplers: Json[]; channels: Json[] }[] };

  it("keeps the motion at its frames through an export and an import, its times as the file stores them", () => {
    const stored = boxMoving(20, 30);
    const json = gltf(stored);
    const input = json.accessors[json.animations[0]!.samplers[0]!.input as number]!;
    expect([input.max, input.count]).toEqual([[Math.fround(1 / 3)], 11]);
    const back = placed(new TextEncoder().encode(JSON.stringify(json)), { ...newScene(), time: stored.time }).scene;
    expect([20, 25, 30].map((frame) => at(back, frame, "Box001")[0])).toEqual([0, 50, 100]);
  });

  it("samples a segment longer than it samples every few frames, to its end", () => {
    const json = gltf(boxMoving(0, MAX_EXPORT_FRAMES + 1));
    const input = json.accessors[json.animations[0]!.samplers[0]!.input as number]!;
    expect([input.count, input.max]).toEqual([5002, [Math.fround((MAX_EXPORT_FRAMES + 1) / 30)]]);
  });
});

describe("Morph targets in glTF", () => {
  /** A box with a Morph whose channel makes it twice as tall, keyed from 0 to 100 over frames 0 to 10. */
  const morphed = (): Scene => {
    const node = nodeFromJson({ id: "n1", kind: "box", name: "Box001", color: "#1a9a70", params: { width: 10, length: 10, height: 10 },
      modifiers: [{ id: "m1", kind: "morph", params: {} }], animation: { modifiers: { m1: { channel_1: [[0, 0, { in: "linear", out: "linear" }], [10, 100, { in: "linear", out: "linear" }]] } } } }) as GeometryNode;
    const base = evaluateNode({ ...node, modifiers: [] }).mesh.positions;
    const deltas = Float32Array.from(base, (value, index) => (index % 3 === 2 ? value : 0));
    let scene: Scene = { ...newScene(), time: { ...newScene().time, end: 10 }, nodes: [node] };
    scene = setMorphChannel(scene, "n1", "m1", { slot: 1, name: "Tall", deltas });
    return setModifierParam(scene, "n1", "m1", "channel_1", 0);
  };
  const bounds = (scene: Scene, frame: number, id: string) => {
    const shown = sceneAt(scene, frame), node = shown.nodes.find((item) => item.id === id) as GeometryNode;
    const box = new Box3(), point = new Vector3(), mesh = shownMesh(shown, node)!, matrix = geometryMatrix(shown, id);
    for (let index = 0; index < mesh.positions.length; index += 3) box.expandByPoint(point.fromArray(mesh.positions, index).applyMatrix4(matrix));
    return [...box.min.toArray(), ...box.max.toArray()].map((value) => Math.round(value * 100) / 100 + 0);
  };

  it("go out as targets with their names, weights and keyed weights, and come back as a Morph's channels and keys", () => {
    const stored = morphed();
    const json = JSON.parse(exportText(gatherExport(stored, { generator: "test", stored }), "gltf", "y")!) as Json & { meshes: Json[]; animations: { channels: { target: Json }[] }[] };
    const mesh = json.meshes[0] as { primitives: { targets: Json[] }[]; weights: number[]; extras: Json };
    expect([Object.keys(mesh.primitives[0]!.targets[0]!), mesh.weights, mesh.extras.targetNames]).toEqual([["POSITION", "NORMAL"], [0], ["Tall"]]);
    expect(json.animations[0]!.channels.map((channel) => channel.target.path)).toEqual(["weights"]);
    const back = placed(new TextEncoder().encode(JSON.stringify(json)), { ...newScene(), time: stored.time }).scene;
    const node = back.nodes.find((item) => item.type === "mesh") as MeshNode;
    const morph = node.modifiers[0] as Modifier;
    expect([morph.kind, morph.channels?.map((channel) => channel.name), node.animation?.modifiers?.m1?.channel_1?.map((key) => [key.frame, key.value])])
      .toEqual(["morph", ["Tall"], [[0, 0], [10, 100]]]);
    for (const frame of [0, 5, 10]) expect(bounds(back, frame, node.id)).toEqual(bounds(stored, frame, "n1"));
  });

  it("read sparse targets, and keep apart vertices that stand together but part in a target", () => {
    const kit = new Kit();
    // Two triangles meeting at (1, 0, 0) twice over: a lip corner the target pulls apart.
    const position = kit.floats([0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 1, 0, 0], "VEC3", { min: [0, -1, 0], max: [1, 1, 0] });
    const base = kit.floats(Array.from({ length: 18 }, () => 0), "VEC3");
    const indices = kit.add(new Uint16Array([1, 5]), "SCALAR", 5123), values = kit.floats([0, 0.5, 0, 0, -0.5, 0], "VEC3");
    const json = kit.json({ meshes: [{ primitives: [{ attributes: { POSITION: position }, targets: [{ POSITION: base }] }], extras: { targetNames: ["Open"] } }], nodes: [{ name: "Lips", mesh: 0 }], scenes: [{ nodes: [0] }] });
    const accessors = json.accessors as Json[];
    accessors[base] = { ...accessors[base], sparse: { count: 2, indices: { bufferView: accessors[indices]!.bufferView, componentType: 5123 }, values: { bufferView: accessors[values]!.bufferView } } };
    const { model, scene } = placed(new TextEncoder().encode(JSON.stringify(json)));
    const node = scene.nodes[0] as MeshNode, channel = (node.modifiers[0] as Modifier).channels![0]!;
    // (0, 0, 0) welds, (1, 0, 0) stays two vertices: five in all, the two lip corners moving apart.
    expect([model.notes, node.mesh.positions.length / 3, channel.name, Array.from(channel.deltas).filter((value) => value !== 0).map((value) => Math.abs(value))]).toEqual([[], 5, "Open", [0.5, 0.5]]);
  });
});
