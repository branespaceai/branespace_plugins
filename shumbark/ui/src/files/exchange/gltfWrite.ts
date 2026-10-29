/**
 * glTF 2.0 output, as .glb or as .gltf with its data embedded. Each exported object is a node with its own
 * transform, under the exported object it hangs from or else under one root node that turns the scene's Z up
 * into glTF's Y up; dummies and group heads are nodes without a mesh, and scene units count as meters.
 * Meshes carry positions, normals from the smoothing groups, and their triangles; materials become
 * metallic-roughness materials (objects without one get one in their wire colour); cameras become
 * perspective cameras. Lights are left out, as glTF lights fade with distance and Studio lights do not.
 * Objects that move over the time segment get one animation, sampled at every frame. A skinned mesh is a node of
 * its own at the top, its vertices where the skin bound them, with the four bones that move each vertex most. A
 * Morph at the top of a stack leaves as morph targets on the mesh it receives (moves of positions and normals, the
 * targets named in the mesh's extras), its amounts as the mesh's weights, keyed ones in the animation.
 */
import { Color, Matrix3, Matrix4, Quaternion, Vector3 } from "three";
import { MATERIAL_PARAMS, physical, type Material } from "../../document/materials";
import type { Transform } from "../../document/nodes";
import { rotationQuaternion } from "../../document/transforms";
import { cornerNormals, transformMesh, triangulateCorners, type PolyMesh } from "../../geometry/mesh/polymesh";
import { defaults } from "../../geometry/objects/params";
import type { ExportMorph, ExportScene } from "./model";

type Json = Record<string, unknown>;

/** Marks the root node that only turns the scene's axes, so reading the file back does not make it a dummy. */
export const AXES_MARK = "shumbark_axes";

interface MeshData { positions: Float32Array; normals: Float32Array; sources: number[]; firsts: number[]; indices: Uint32Array; min: number[]; max: number[] }

/**
 * Positions and normals per distinct (vertex, normal) pair, the mesh vertex each came from and its first corner,
 * and the triangles over them.
 */
function meshData(mesh: PolyMesh): MeshData {
  const normal = cornerNormals(mesh);
  const corners = mesh.faceVertices.length;
  const positions: number[] = [], normals: number[] = [], sources: number[] = [], firsts: number[] = [];
  const slot = new Int32Array(corners);
  // Corners of one vertex that share a normal share an output vertex; the lists stay short.
  const byVertex = new Map<number, number[]>();
  for (let corner = 0; corner < corners; corner += 1) {
    const vertex = mesh.faceVertices[corner]!;
    const nx = normal[corner * 3]!, ny = normal[corner * 3 + 1]!, nz = normal[corner * 3 + 2]!;
    const seen = byVertex.get(vertex) ?? [];
    let found = seen.find((out) => normals[out * 3] === nx && normals[out * 3 + 1] === ny && normals[out * 3 + 2] === nz);
    if (found === undefined) {
      found = positions.length / 3;
      positions.push(mesh.positions[vertex * 3]!, mesh.positions[vertex * 3 + 1]!, mesh.positions[vertex * 3 + 2]!);
      normals.push(nx, ny, nz);
      sources.push(vertex);
      firsts.push(corner);
      seen.push(found);
      byVertex.set(vertex, seen);
    }
    slot[corner] = found;
  }
  const triangles = triangulateCorners(mesh);
  const indices = new Uint32Array(triangles.length);
  for (let at = 0; at < triangles.length; at += 1) indices[at] = slot[triangles[at]!]!;
  return { positions: new Float32Array(positions), normals: new Float32Array(normals), sources, firsts, indices, ...bounds(positions) };
}

/** The least and most of each axis, as the 32-bit floats a file holds. */
function bounds(values: ArrayLike<number>): { min: number[]; max: number[] } {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let at = 0; at < values.length; at += 1) {
    min[at % 3] = Math.min(min[at % 3]!, Math.fround(values[at]!));
    max[at % 3] = Math.max(max[at % 3]!, Math.fround(values[at]!));
  }
  return { min, max };
}

/** The scene's Z up turned into glTF's Y up, as the root node turns it. */
const Y_UP = new Matrix4().makeRotationX(-Math.PI / 2);

/** The scene as glTF: a .glb container, or .gltf text whose buffer is a base64 data URI. */
export function writeGltf(scene: ExportScene, binary: boolean): Blob {
  if (!binary) return new Blob([gltfText(scene)], { type: "model/gltf+json" });
  const { text, bin } = build(scene, true);
  return glb(text, bin);
}

/** The scene as .gltf text, its data embedded. */
export function gltfText(scene: ExportScene): string {
  return build(scene, false).text;
}

function build(scene: ExportScene, binary: boolean): { text: string; bin: Uint8Array } {
  const chunks: Uint8Array[] = [];
  let length = 0;
  const bufferViews: Json[] = [], accessors: Json[] = [];
  /** Data into the buffer, as a view; `target` says what vertex data or indices it holds (none for animation and skins). */
  const append = (data: Uint8Array, target?: number) => {
    const pad = (4 - (length % 4)) % 4;
    if (pad) { chunks.push(new Uint8Array(pad)); length += pad; }
    bufferViews.push({ buffer: 0, byteOffset: length, byteLength: data.byteLength, ...(target === undefined ? {} : { target }) });
    chunks.push(data);
    length += data.byteLength;
    return bufferViews.length - 1;
  };
  const bytesOf = (array: Float32Array | Uint16Array | Uint32Array) => new Uint8Array(array.buffer, array.byteOffset, array.byteLength);

  const materials: Json[] = [];
  const materialSlots = new Map<string, number>();
  const materialFor = (material: Material | undefined, color: number): number => {
    const key = material ? `m:${material.id}` : `c:${color}`;
    let index = materialSlots.get(key);
    if (index === undefined) {
      index = materials.length;
      materials.push(gltfMaterial(material, color));
      materialSlots.set(key, index);
    }
    return index;
  };

  const meshes: Json[] = [];
  /**
   * A morph's targets for the vertices `data` made of its mesh moved by `turn` (a matrix put into them, if any): how
   * far each vertex moves and how its normal changes, at full weight.
   */
  const targetsFor = (morph: ExportMorph, data: MeshData, turn: Matrix4 | undefined): Json[] => morph.deltas.map((deltas) => {
    const linear = turn && new Matrix3().setFromMatrix4(turn);
    const moved = { ...morph.base, positions: Float32Array.from(morph.base.positions, (value, at) => value + deltas[at]!) };
    const normals = cornerNormals(turn ? transformMesh(moved, turn) : moved);
    const count = data.sources.length, position = new Float32Array(count * 3), normal = new Float32Array(count * 3), move = new Vector3();
    data.sources.forEach((source, vertex) => {
      move.fromArray(deltas, source * 3);
      if (linear) move.applyMatrix3(linear);
      move.toArray(position, vertex * 3);
      for (let axis = 0; axis < 3; axis += 1) normal[vertex * 3 + axis] = normals[data.firsts[vertex]! * 3 + axis]! - data.normals[vertex * 3 + axis]!;
    });
    accessors.push({ bufferView: append(bytesOf(position), 34962), componentType: 5126, count, type: "VEC3", ...bounds(position) });
    accessors.push({ bufferView: append(bytesOf(normal), 34962), componentType: 5126, count, type: "VEC3" });
    return { POSITION: accessors.length - 2, NORMAL: accessors.length - 1 };
  });
  /** A mesh's morph targets on its primitive, its weights and the targets' names, as exporters write them. */
  const morphed = (morph: ExportMorph | undefined, data: MeshData, turn: Matrix4 | undefined) => (morph ? {
    targets: targetsFor(morph, data, turn), json: { weights: [...morph.weights], extras: { targetNames: [...morph.names] } },
  } : undefined);
  const meshSlots = new Map<PolyMesh, Map<number, number>>();
  /** The glTF mesh of an exported mesh, shared by objects with the same polygons and material; undefined without triangles. */
  const meshFor = (index: number, offset: Matrix4 | undefined): number | undefined => {
    const object = scene.meshes[index]!;
    const material = materialFor(object.material, object.color);
    if (object.morph) {
      // The mesh the Morph receives, its targets its own: never shared.
      const data = meshData(offset ? transformMesh(object.morph.base, offset) : object.morph.base);
      if (data.indices.length === 0) return undefined;
      const first = writeVertices(data), morph = morphed(object.morph, data, offset)!;
      meshes.push({ name: object.name, primitives: [{ attributes: { POSITION: first, NORMAL: first + 1 }, indices: first + 2, material, mode: 4, targets: morph.targets }], ...morph.json });
      return meshes.length - 1;
    }
    // Geometry apart from its pivot is written where it sits, so the node stays the pivot.
    const polygons = offset ? transformMesh(object.mesh, offset) : object.mesh;
    let byMaterial = meshSlots.get(polygons);
    if (!byMaterial) { byMaterial = new Map(); meshSlots.set(polygons, byMaterial); }
    let mesh = byMaterial.get(material);
    if (mesh === undefined) {
      const data = meshData(polygons);
      if (data.indices.length === 0) return undefined;
      const first = writeVertices(data);
      mesh = meshes.length;
      meshes.push({ name: object.name, primitives: [{ attributes: { POSITION: first, NORMAL: first + 1 }, indices: first + 2, material, mode: 4 }] });
      byMaterial.set(material, mesh);
    }
    return mesh;
  };
  /** Positions, normals and indices as accessors, in that order; the first one's index. */
  function writeVertices(data: MeshData): number {
    const vertices = data.positions.length / 3;
    const wide = vertices > 65535;
    accessors.push({ bufferView: append(bytesOf(data.positions), 34962), componentType: 5126, count: vertices, type: "VEC3", min: data.min, max: data.max });
    accessors.push({ bufferView: append(bytesOf(data.normals), 34962), componentType: 5126, count: vertices, type: "VEC3" });
    accessors.push({ bufferView: append(bytesOf(wide ? data.indices : Uint16Array.from(data.indices)), 34963), componentType: wide ? 5125 : 5123, count: data.indices.length, type: "SCALAR" });
    return accessors.length - 3;
  }
  const cameras: Json[] = [];
  const nodes: Json[] = [{}];
  const roots: number[] = [];
  const children = new Map<number, number[]>();
  const skinned = new Set((scene.skins ?? []).map((skin) => skin.node));
  for (const [index, entry] of scene.nodes.entries()) {
    const at = nodes.length;
    const node: Json = { name: entry.name, ...trs(entry.camera === undefined ? entry.transform : { ...entry.transform, scale: [1, 1, 1] }) };
    // A skinned object's mesh goes with its skin, at the top; the node keeps its place for what hangs from it.
    const mesh = entry.mesh === undefined || skinned.has(index) ? undefined : meshFor(entry.mesh, entry.offset);
    if (mesh !== undefined) node.mesh = mesh;
    const camera = entry.camera === undefined ? undefined : scene.cameras[entry.camera];
    if (camera) {
      // Studio cameras keep a horizontal field of view; glTF wants the vertical one.
      const yfov = 2 * Math.atan(Math.tan((camera.fov * Math.PI) / 360) / scene.aspect);
      cameras.push({ name: camera.name, type: "perspective", perspective: { yfov, aspectRatio: scene.aspect, znear: Math.max(1e-4, camera.targetDistance * 1e-3) } });
      node.camera = cameras.length - 1;
    }
    nodes.push(node);
    // Exported nodes come parents first, so a parent is already in place: node 0 is the root, so it is one along.
    if (entry.parent === undefined) roots.push(at);
    else children.set(entry.parent + 1, [...(children.get(entry.parent + 1) ?? []), at]);
  }
  for (const [parent, list] of children) nodes[parent] = { ...nodes[parent], children: list };
  // A quarter turn about X takes the scene's Z up to glTF's Y up; the mark tells imports that the node holds nothing else.
  nodes[0] = { name: scene.name, rotation: [-Math.SQRT1_2, 0, 0, Math.SQRT1_2], ...(roots.length ? { children: roots } : {}), extras: { [AXES_MARK]: true } };
  const skins: Json[] = [], tops: number[] = [];
  /** The glTF node holding each exported node's mesh, where that is not its own (skinned meshes stand at the top). */
  const holders = new Map<number, number>();
  for (const skin of scene.skins ?? []) {
    // Its vertices stand in the glTF world as the skin bound them, its node at the top with no transform: viewers
    // that ignore a skinned node's own transform, as glTF asks, and those that apply it then show the same thing.
    const object = scene.meshes[scene.nodes[skin.node]!.mesh!]!;
    const bound = Y_UP.clone().multiply(skin.bind);
    const data = meshData(transformMesh(skin.mesh, bound));
    if (data.indices.length === 0) continue;
    const count = data.positions.length / 3;
    const joints = new Uint16Array(count * 4), weights = new Float32Array(count * 4);
    data.sources.forEach((source, vertex) => {
      joints.set(skin.bones.subarray(source * 4, source * 4 + 4), vertex * 4);
      weights.set(skin.weights.subarray(source * 4, source * 4 + 4), vertex * 4);
    });
    const wide = count > 65535;
    accessors.push({ bufferView: append(bytesOf(data.positions), 34962), componentType: 5126, count, type: "VEC3", min: data.min, max: data.max });
    accessors.push({ bufferView: append(bytesOf(data.normals), 34962), componentType: 5126, count, type: "VEC3" });
    accessors.push({ bufferView: append(bytesOf(joints), 34962), componentType: 5123, count, type: "VEC4" });
    accessors.push({ bufferView: append(bytesOf(weights), 34962), componentType: 5126, count, type: "VEC4" });
    accessors.push({ bufferView: append(bytesOf(wide ? data.indices : Uint16Array.from(data.indices)), 34963), componentType: wide ? 5125 : 5123, count: data.indices.length, type: "SCALAR" });
    const first = accessors.length - 5;
    const morph = morphed(object.morph, data, bound);
    meshes.push({ name: object.name, primitives: [{
      attributes: { POSITION: first, NORMAL: first + 1, JOINTS_0: first + 2, WEIGHTS_0: first + 3 }, indices: first + 4, material: materialFor(object.material, object.color), mode: 4,
      ...(morph ? { targets: morph.targets } : {}),
    }], ...morph?.json });
    // Each bone's inverse bind matrix takes the bound vertices from the glTF world into the bone's own space.
    const inverse = new Float32Array(skin.binds.length * 16);
    skin.binds.forEach((bind, joint) => inverse.set(Y_UP.clone().multiply(bind).invert().elements, joint * 16));
    accessors.push({ bufferView: append(bytesOf(inverse)), componentType: 5126, count: skin.binds.length, type: "MAT4" });
    skins.push({ name: object.name, joints: skin.joints.map((joint) => joint + 1), inverseBindMatrices: accessors.length - 1 });
    tops.push(nodes.length);
    holders.set(skin.node, nodes.length);
    nodes.push({ name: object.name, mesh: meshes.length - 1, skin: skins.length - 1 });
  }
  const animations = scene.animation ? [animationJson(scene, append, accessors, bytesOf, holders)] : [];
  const pad = (4 - (length % 4)) % 4;
  if (pad) { chunks.push(new Uint8Array(pad)); length += pad; }
  const bin = new Uint8Array(length);
  let at = 0;
  for (const chunk of chunks) { bin.set(chunk, at); at += chunk.byteLength; }
  const json: Json = {
    asset: { version: "2.0", generator: scene.generator },
    scene: 0, scenes: [{ name: scene.name, nodes: [0, ...tops] }], nodes,
    ...(meshes.length ? { meshes } : {}), ...(materials.length ? { materials } : {}), ...(cameras.length ? { cameras } : {}),
    ...(skins.length ? { skins } : {}), ...(animations.length ? { animations } : {}),
    ...(accessors.length ? { accessors, bufferViews } : {}),
    ...(length ? { buffers: [{ byteLength: length, ...(binary ? {} : { uri: `data:application/octet-stream;base64,${base64(bin)}` }) }] } : {}),
    ...(materials.some((material) => "extensions" in material) ? { extensionsUsed: ["KHR_materials_specular"] } : {}),
  };
  return { text: JSON.stringify(json), bin };
}

/** The GLB container: a 12-byte header, the description padded with spaces, then the data padded with zeros. */
function glb(text: string, bin: Uint8Array): Blob {
  const length = bin.byteLength;
  const body = new TextEncoder().encode(text);
  const jsonLength = body.byteLength + ((4 - (body.byteLength % 4)) % 4);
  const total = 12 + 8 + jsonLength + (length ? 8 + length : 0);
  const out = new Uint8Array(total);
  const view = new DataView(out.buffer);
  view.setUint32(0, 0x46546c67, true);
  view.setUint32(4, 2, true);
  view.setUint32(8, total, true);
  view.setUint32(12, jsonLength, true);
  view.setUint32(16, 0x4e4f534a, true);
  out.fill(0x20, 20, 20 + jsonLength);
  out.set(body, 20);
  if (length) {
    view.setUint32(20 + jsonLength, length, true);
    view.setUint32(24 + jsonLength, 0x004e4942, true);
    out.set(bin, 28 + jsonLength);
  }
  return new Blob([out], { type: "model/gltf-binary" });
}

/**
 * The animation: one sampler per moving part of each moving node (its translation, rotation or scale), and per node
 * whose morph weights move, all on the same times, straight from frame to frame. A camera's scale stays out, as its
 * node has none; weights go to the node holding the mesh (`holders`, for skinned meshes standing at the top).
 */
function animationJson(scene: ExportScene, append: (data: Uint8Array, target?: number) => number, accessors: Json[],
  bytesOf: (array: Float32Array) => Uint8Array, holders: ReadonlyMap<number, number>): Json {
  const { times, tracks, weights } = scene.animation!;
  accessors.push({ bufferView: append(bytesOf(Float32Array.from(times))), componentType: 5126, count: times.length, type: "SCALAR", min: [Math.fround(times[0]!)], max: [Math.fround(times.at(-1)!)] });
  const input = accessors.length - 1;
  const samplers: Json[] = [], channels: Json[] = [];
  const add = (node: number, path: string, values: Float32Array, type: string) => {
    accessors.push({ bufferView: append(bytesOf(values)), componentType: 5126, count: times.length, type });
    samplers.push({ input, output: accessors.length - 1, interpolation: "LINEAR" });
    channels.push({ sampler: samplers.length - 1, target: { node: node + 1, path } });
  };
  const varies = (values: Float32Array, size: number) => values.some((value, at) => Math.abs(value - values[at % size]!) > 1e-6 * Math.max(1, Math.abs(value)));
  for (const { node, transforms } of tracks) {
    const translation = Float32Array.from(transforms.flatMap((transform) => transform.position));
    // Each quaternion on the side of the last, so playback turns the short way between frames.
    const rotation = new Float32Array(transforms.length * 4);
    const turn = new Quaternion(), last = new Quaternion();
    transforms.forEach((transform, at) => {
      rotationQuaternion(transform.rotation, turn);
      if (at > 0 && turn.dot(last) < 0) turn.set(-turn.x, -turn.y, -turn.z, -turn.w);
      rotation.set([turn.x, turn.y, turn.z, turn.w], at * 4);
      last.copy(turn);
    });
    const scale = Float32Array.from(transforms.flatMap((transform) => transform.scale));
    if (varies(translation, 3)) add(node, "translation", translation, "VEC3");
    if (varies(rotation, 4)) add(node, "rotation", rotation, "VEC4");
    if (scene.nodes[node]!.camera === undefined && varies(scale, 3)) add(node, "scale", scale, "VEC3");
  }
  for (const { node, values } of weights ?? []) {
    accessors.push({ bufferView: append(bytesOf(values)), componentType: 5126, count: values.length, type: "SCALAR" });
    samplers.push({ input, output: accessors.length - 1, interpolation: "LINEAR" });
    channels.push({ sampler: samplers.length - 1, target: { node: holders.get(node) ?? node + 1, path: "weights" } });
  }
  return { name: scene.name, samplers, channels };
}

function trs(transform: Transform): Json {
  const turn = rotationQuaternion(transform.rotation);
  const [x, y, z] = transform.position, [sx, sy, sz] = transform.scale;
  return {
    ...(x || y || z ? { translation: [x, y, z] } : {}),
    ...(turn.x || turn.y || turn.z ? { rotation: [turn.x, turn.y, turn.z, turn.w] } : {}),
    ...(sx !== 1 || sy !== 1 || sz !== 1 ? { scale: [sx, sy, sz] } : {}),
  };
}

/** A metallic-roughness material from a Studio material, or from a wire colour with the default values. */
function gltfMaterial(material: Material | undefined, wireColor: number): Json {
  const params = material?.params ?? { ...defaults(MATERIAL_PARAMS), diffuse: `#${wireColor.toString(16).padStart(6, "0")}` };
  const look = physical(params);
  // glTF colours are linear; three.js keeps colours linear once set from sRGB hex.
  const color = new Color(look.color);
  const round = (value: number) => Math.round(value * 1e6) / 1e6;
  return {
    name: material?.name ?? `Color #${wireColor.toString(16).padStart(6, "0")}`,
    pbrMetallicRoughness: {
      baseColorFactor: [round(color.r), round(color.g), round(color.b), round(look.opacity)],
      metallicFactor: round(look.metalness), roughnessFactor: round(look.roughness),
    },
    ...(look.emissive > 0 ? { emissiveFactor: [round(color.r * look.emissive), round(color.g * look.emissive), round(color.b * look.emissive)] } : {}),
    ...(look.opacity < 1 ? { alphaMode: "BLEND" } : {}),
    doubleSided: true,
    ...(look.specularIntensity !== 1 ? { extensions: { KHR_materials_specular: { specularFactor: round(look.specularIntensity) } } } : {}),
  };
}

function base64(bytes: Uint8Array): string {
  let text = "";
  for (let at = 0; at < bytes.length; at += 0x8000) text += String.fromCharCode(...bytes.subarray(at, at + 0x8000));
  return btoa(text);
}
