/**
 * glTF 2.0 output, as .glb or as .gltf with its data embedded. Each exported object is a node with its own
 * transform, under the exported object it hangs from or else under one root node that turns the scene's Z up
 * into glTF's Y up; dummies and group heads are nodes without a mesh, and scene units count as meters.
 * Meshes carry positions, normals from the smoothing groups, and their triangles; materials become
 * metallic-roughness materials (objects without one get one in their wire colour); cameras become
 * perspective cameras. Lights are left out, as glTF lights fade with distance and Studio lights do not.
 */
import { Color, type Matrix4 } from "three";
import { MATERIAL_PARAMS, physical, type Material } from "../../document/materials";
import type { Transform } from "../../document/nodes";
import { rotationQuaternion } from "../../document/transforms";
import { cornerNormals, transformMesh, triangulateCorners, type PolyMesh } from "../../geometry/mesh/polymesh";
import { defaults } from "../../geometry/objects/params";
import type { ExportScene } from "./model";

type Json = Record<string, unknown>;

/** Marks the root node that only turns the scene's axes, so reading the file back does not make it a dummy. */
export const AXES_MARK = "shumbark_axes";

/** Positions and normals per distinct (vertex, normal) pair, and the triangles over them. */
function meshData(mesh: PolyMesh): { positions: Float32Array; normals: Float32Array; indices: Uint32Array; min: number[]; max: number[] } {
  const normal = cornerNormals(mesh);
  const corners = mesh.faceVertices.length;
  const positions: number[] = [], normals: number[] = [];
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
      seen.push(found);
      byVertex.set(vertex, seen);
    }
    slot[corner] = found;
  }
  const triangles = triangulateCorners(mesh);
  const indices = new Uint32Array(triangles.length);
  for (let at = 0; at < triangles.length; at += 1) indices[at] = slot[triangles[at]!]!;
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let at = 0; at < positions.length; at += 1) {
    min[at % 3] = Math.min(min[at % 3]!, Math.fround(positions[at]!));
    max[at % 3] = Math.max(max[at % 3]!, Math.fround(positions[at]!));
  }
  return { positions: new Float32Array(positions), normals: new Float32Array(normals), indices, min, max };
}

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
  const append = (data: Uint8Array, target: number) => {
    const pad = (4 - (length % 4)) % 4;
    if (pad) { chunks.push(new Uint8Array(pad)); length += pad; }
    bufferViews.push({ buffer: 0, byteOffset: length, byteLength: data.byteLength, target });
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
  const meshSlots = new Map<PolyMesh, Map<number, number>>();
  /** The glTF mesh of an exported mesh, shared by objects with the same polygons and material; undefined without triangles. */
  const meshFor = (index: number, offset: Matrix4 | undefined): number | undefined => {
    const object = scene.meshes[index]!;
    // Geometry apart from its pivot is written where it sits, so the node stays the pivot.
    const polygons = offset ? transformMesh(object.mesh, offset) : object.mesh;
    const material = materialFor(object.material, object.color);
    let byMaterial = meshSlots.get(polygons);
    if (!byMaterial) { byMaterial = new Map(); meshSlots.set(polygons, byMaterial); }
    let mesh = byMaterial.get(material);
    if (mesh === undefined) {
      const data = meshData(polygons);
      if (data.indices.length === 0) return undefined;
      const vertices = data.positions.length / 3;
      const wide = vertices > 65535;
      accessors.push({ bufferView: append(bytesOf(data.positions), 34962), componentType: 5126, count: vertices, type: "VEC3", min: data.min, max: data.max });
      accessors.push({ bufferView: append(bytesOf(data.normals), 34962), componentType: 5126, count: vertices, type: "VEC3" });
      accessors.push({ bufferView: append(bytesOf(wide ? data.indices : Uint16Array.from(data.indices)), 34963), componentType: wide ? 5125 : 5123, count: data.indices.length, type: "SCALAR" });
      mesh = meshes.length;
      meshes.push({ name: object.name, primitives: [{ attributes: { POSITION: accessors.length - 3, NORMAL: accessors.length - 2 }, indices: accessors.length - 1, material, mode: 4 }] });
      byMaterial.set(material, mesh);
    }
    return mesh;
  };
  const cameras: Json[] = [];
  const nodes: Json[] = [{}];
  const roots: number[] = [];
  const children = new Map<number, number[]>();
  for (const entry of scene.nodes) {
    const at = nodes.length;
    const node: Json = { name: entry.name, ...trs(entry.camera === undefined ? entry.transform : { ...entry.transform, scale: [1, 1, 1] }) };
    const mesh = entry.mesh === undefined ? undefined : meshFor(entry.mesh, entry.offset);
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
  const pad = (4 - (length % 4)) % 4;
  if (pad) { chunks.push(new Uint8Array(pad)); length += pad; }
  const bin = new Uint8Array(length);
  let at = 0;
  for (const chunk of chunks) { bin.set(chunk, at); at += chunk.byteLength; }
  const json: Json = {
    asset: { version: "2.0", generator: scene.generator },
    scene: 0, scenes: [{ name: scene.name, nodes: [0] }], nodes,
    ...(meshes.length ? { meshes } : {}), ...(materials.length ? { materials } : {}), ...(cameras.length ? { cameras } : {}),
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
