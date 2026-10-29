/**
 * glTF 2.0, as .glb or as .gltf with its data embedded: meshes (triangles, strips and fans) under their node
 * transforms, metallic-roughness materials as Studio materials, and perspective cameras. glTF is Y up and
 * measured in meters. Data in separate files, compressed or quantized geometry, textures, animation, skins,
 * morph targets and lights are not read. Each primitive becomes an object of its own, as it has one material.
 */
import { Color, LinearSRGBColorSpace, Matrix4, Quaternion, Vector3 } from "three";
import { MAX_NODES } from "../../document/nodes";
import type { PolyMesh } from "../../geometry/mesh/polymesh";
import { AXES_MARK } from "./gltfWrite";
import { cleanName, ExchangeError, follows, MeshAssembler, VertexWelder, type ImportedMaterial, type ImportedModel, type ImportedObject } from "./model";

const GLB_MAGIC = 0x46546c67;
const JSON_CHUNK = 0x4e4f534a;
const BIN_CHUNK = 0x004e4942;
const MAX_DEPTH = 64;
/** Required extensions that change only how materials look, which an import may leave out. */
const IGNORABLE = new Set(["KHR_materials_emissive_strength", "KHR_materials_specular", "KHR_materials_ior", "KHR_materials_unlit", "KHR_texture_transform", "KHR_lights_punctual"]);
const COMPONENT_BYTES: Readonly<Record<number, number>> = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const TYPE_SIZES: Readonly<Record<string, number>> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT2: 4, MAT3: 9, MAT4: 16 };

type Json = Readonly<Record<string, unknown>>;

export const isGlb = (bytes: Uint8Array) => bytes.length >= 12 && dataView(bytes).getUint32(0, true) === GLB_MAGIC;
const dataView = (bytes: Uint8Array) => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);

export function readGltf(bytes: Uint8Array, fallbackName: string): ImportedModel {
  const binary = isGlb(bytes);
  const { json, bin } = binary ? splitGlb(bytes) : { json: parseJson(new TextDecoder().decode(bytes)), bin: undefined };
  const asset = record(json.asset, "The asset description");
  if (typeof asset.version !== "string" || !/^2\./.test(asset.version)) throw new ExchangeError("Only glTF 2.0 files can be imported.");
  const required = list(json.extensionsRequired, "The required extensions").map(String).filter((name) => !IGNORABLE.has(name));
  if (required.length > 0) throw new ExchangeError(`The file needs ${required.join(", ")}, which this release cannot read.`);
  return new GltfReader(json, bin, fallbackName).read(binary ? "glTF binary (GLB)" : "glTF");
}

function splitGlb(bytes: Uint8Array): { json: Json; bin: Uint8Array | undefined } {
  const view = dataView(bytes);
  if (view.getUint32(4, true) !== 2) throw new ExchangeError("Only glTF 2.0 files can be imported.");
  const length = view.getUint32(8, true);
  if (length > bytes.length || length < 20) throw new ExchangeError("The file is cut short.");
  let json: Json | undefined, bin: Uint8Array | undefined;
  for (let at = 12; at + 8 <= length;) {
    const size = view.getUint32(at, true), type = view.getUint32(at + 4, true);
    if (at + 8 + size > length) throw new ExchangeError("The file is cut short.");
    const data = bytes.subarray(at + 8, at + 8 + size);
    if (type === JSON_CHUNK && !json) json = parseJson(new TextDecoder().decode(data));
    else if (type === BIN_CHUNK && !bin) bin = data;
    at += 8 + size;
  }
  if (!json) throw new ExchangeError("The file has no glTF description.");
  return { json, bin };
}

function parseJson(text: string): Json {
  try {
    return record(JSON.parse(text), "The file");
  } catch (error) {
    throw error instanceof ExchangeError ? error : new ExchangeError("The file is not valid glTF: its description is not JSON.");
  }
}

class GltfReader {
  readonly #objects: ImportedObject[] = [];
  readonly #notes = new Set<string>();
  readonly #buffers = new Map<number, Uint8Array>();
  readonly #primitives = new Map<string, PolyMesh | undefined>();
  #visited = 0;

  constructor(private readonly json: Json, private readonly bin: Uint8Array | undefined, private readonly fallbackName: string) {}

  read(format: string): ImportedModel {
    const nodes = list(this.json.nodes, "The node list");
    const scenes = list(this.json.scenes, "The scene list");
    let roots: unknown[];
    if (scenes.length > 0) {
      const index = this.json.scene === undefined ? 0 : integer(this.json.scene, "The scene index", scenes.length - 1);
      roots = list(record(scenes[index], "A scene").nodes, "A scene's nodes");
    } else {
      const children = new Set(nodes.flatMap((node) => list(record(node, "A node").children, "A node's children")));
      roots = nodes.map((_, index) => index).filter((index) => !children.has(index));
    }
    for (const root of roots) this.#visit(integer(root, "A node index", nodes.length - 1), new Matrix4(), 0, new Set());
    if (!this.#objects.some((object) => object.kind !== "dummy")) throw new ExchangeError("The file has no meshes to import.");
    const materials = list(this.json.materials, "The material list").map((value) => this.#material(record(value, "A material")));
    if (list(this.json.textures, "The texture list").length > 0 || list(this.json.images, "The image list").length > 0) {
      this.#notes.add("Textures were left out; materials keep their colours.");
    }
    if (list(this.json.animations, "The animation list").length > 0) this.#notes.add("Animations were left out.");
    if (list(this.json.extensionsUsed, "The extensions used").includes("KHR_lights_punctual")) this.#notes.add("Lights were left out.");
    return { format, objects: this.#objects, materials, up: "y", notes: [...this.#notes] };
  }

  /** Reads a node and what hangs from it; `anchor` is the object its parent became, which its own objects hang from. */
  #visit(index: number, parent: Matrix4, depth: number, path: ReadonlySet<number>, anchor?: number): void {
    if (depth > MAX_DEPTH) throw new ExchangeError("The nodes are nested too deeply.");
    if (path.has(index)) throw new ExchangeError("The nodes contain each other in a loop.");
    if (++this.#visited > MAX_NODES) throw new ExchangeError(`The file has more than ${MAX_NODES} nodes.`);
    const nodes = list(this.json.nodes, "The node list");
    const node = record(nodes[index], "A node");
    const world = parent.clone().multiply(nodeMatrix(node));
    const meshes = list(this.json.meshes, "The mesh list");
    let name = cleanName(typeof node.name === "string" ? node.name : undefined);
    // What the node shows, its mesh's primitives and its camera, gathered first: how many there are decides its place.
    const parts: ImportedObject[] = [];
    if (node.mesh !== undefined) {
      const meshIndex = integer(node.mesh, "A mesh index", meshes.length - 1);
      const mesh = record(meshes[meshIndex], "A mesh");
      name ??= cleanName(typeof mesh.name === "string" ? mesh.name : undefined) ?? this.fallbackName;
      const primitives = list(mesh.primitives, "A mesh's primitives");
      primitives.forEach((value, at) => {
        const primitive = record(value, "A primitive");
        const key = `${meshIndex}/${at}`;
        if (!this.#primitives.has(key)) this.#primitives.set(key, this.#primitive(primitive, `${name} ${at + 1}`));
        const built = this.#primitives.get(key);
        if (!built) return;
        const material = primitive.material === undefined ? undefined
          : integer(primitive.material, "A material index", list(this.json.materials, "The material list").length - 1);
        parts.push({ kind: "mesh", name: primitives.length > 1 ? `${name} ${at + 1}` : name!, mesh: built, matrix: world, ...(material === undefined ? {} : { material }) });
      });
      if (node.skin !== undefined) this.#notes.add("Skins were left out; skinned meshes arrive in their rest pose.");
    }
    if (node.camera !== undefined) {
      const cameras = list(this.json.cameras, "The camera list");
      const camera = record(cameras[integer(node.camera, "A camera index", cameras.length - 1)], "A camera");
      if (camera.type === "perspective") {
        const lens = record(camera.perspective, "A perspective camera");
        const yfov = number(lens.yfov, "A camera's field of view");
        const aspect = lens.aspectRatio === undefined ? 4 / 3 : number(lens.aspectRatio, "A camera's aspect ratio");
        if (yfov > 0 && yfov < Math.PI && aspect > 0) {
          // Studio cameras keep a horizontal field of view.
          const fov = (2 * Math.atan(Math.tan(yfov / 2) * aspect) * 180) / Math.PI;
          parts.push({ kind: "camera", name: name ?? cleanName(typeof camera.name === "string" ? camera.name : undefined) ?? "Camera", params: { fov }, matrix: world });
        }
      } else {
        this.#notes.add("Orthographic cameras were left out.");
      }
    }
    const children = list(node.children, "A node's children");
    const hang = (object: ImportedObject, from: number | undefined) => {
      this.#objects.push(from === undefined ? object : { ...object, parent: from });
      return this.#objects.length - 1;
    };
    // One part stands for the node. Several, or none with children below, hang from a dummy that does, as the node held them;
    // the root a Studio export adds to turn its axes holds nothing of its own.
    const axes = depth === 0 && parts.length === 0 && node.extras !== null && typeof node.extras === "object" && (node.extras as Json)[AXES_MARK] === true;
    let own = anchor;
    if (parts.length === 1) own = hang(parts[0]!, anchor);
    else if (!axes && (parts.length > 1 || children.length > 0)) {
      own = hang({ kind: "dummy", name: name ?? "", matrix: world }, anchor);
      for (const part of parts) hang(part, own);
    }
    const inner = new Set(path).add(index);
    for (const child of children) this.#visit(integer(child, "A node index", nodes.length - 1), world, depth + 1, inner, own);
  }

  /** One primitive as a welded polygon mesh; undefined for points and lines. */
  #primitive(primitive: Json, name: string): PolyMesh | undefined {
    const mode = primitive.mode === undefined ? 4 : integer(primitive.mode, "A primitive's mode", 6);
    if (mode < 4) { this.#notes.add("Points and lines were left out."); return undefined; }
    if (primitive.targets !== undefined) this.#notes.add("Morph targets were left out.");
    const attributes = record(primitive.attributes, "A primitive's attributes");
    if (attributes.POSITION === undefined) return undefined;
    const positions = this.#floats(attributes.POSITION, "Positions");
    if (!positions) throw new ExchangeError(`${name} stores its positions in a form this release cannot read.`);
    const count = positions.length / 3;
    const normals = attributes.NORMAL === undefined ? undefined : this.#floats(attributes.NORMAL, "Normals");
    const indices = primitive.indices === undefined ? Uint32Array.from({ length: count }, (_, at) => at) : this.#indices(primitive.indices, count);
    const mesh = new MeshAssembler(name);
    const welder = new VertexWelder(mesh);
    const welded = new Int32Array(count).fill(-1);
    const weld = (vertex: number) => {
      if (welded[vertex]! < 0) welded[vertex] = welder.index(positions[vertex * 3]!, positions[vertex * 3 + 1]!, positions[vertex * 3 + 2]!);
      return welded[vertex]!;
    };
    const face = [0, 0, 0];
    const a = new Vector3(), b = new Vector3(), c = new Vector3();
    const add = (i: number, j: number, k: number) => {
      a.fromArray(positions, i * 3); b.fromArray(positions, j * 3); c.fromArray(positions, k * 3);
      const n = b.sub(a).cross(c.sub(a));
      const flat = !normals || [i, j, k].every((v) => follows(n.x, n.y, n.z, normals[v * 3]!, normals[v * 3 + 1]!, normals[v * 3 + 2]!));
      face[0] = weld(i); face[1] = weld(j); face[2] = weld(k);
      mesh.face(face, 3, flat ? 0 : 1);
    };
    if (mode === 4) for (let at = 0; at + 2 < indices.length; at += 3) add(indices[at]!, indices[at + 1]!, indices[at + 2]!);
    else if (mode === 5) for (let at = 0; at + 2 < indices.length; at += 1) {
      // Every other strip triangle turns the other way.
      if (at % 2 === 0) add(indices[at]!, indices[at + 1]!, indices[at + 2]!); else add(indices[at + 1]!, indices[at]!, indices[at + 2]!);
    }
    else for (let at = 1; at + 1 < indices.length; at += 1) add(indices[0]!, indices[at]!, indices[at + 1]!);
    return mesh.faces > 0 ? mesh.build() : undefined;
  }

  /** A VEC3 float accessor as numbers; undefined when it is stored otherwise (normalized integers, for one). */
  #floats(index: unknown, what: string): Float32Array | undefined {
    const access = this.#accessor(index, what);
    if (access.type !== "VEC3" || access.componentType !== 5126) return undefined;
    const out = new Float32Array(access.count * 3);
    for (let item = 0; item < access.count; item += 1) {
      for (let axis = 0; axis < 3; axis += 1) {
        const value = access.view ? access.view.getFloat32(access.offset + item * access.stride + axis * 4, true) : 0;
        if (!Number.isFinite(value)) throw new ExchangeError(`${what} include a value that is not a number.`);
        out[item * 3 + axis] = value;
      }
    }
    return out;
  }

  #indices(index: unknown, vertices: number): Uint32Array {
    const access = this.#accessor(index, "Indices");
    if (access.type !== "SCALAR" || ![5121, 5123, 5125].includes(access.componentType)) throw new ExchangeError("Indices are stored in a form glTF does not allow.");
    const out = new Uint32Array(access.count);
    for (let item = 0; item < access.count; item += 1) {
      const at = access.offset + item * access.stride;
      const value = !access.view ? 0 : access.componentType === 5121 ? access.view.getUint8(at)
        : access.componentType === 5123 ? access.view.getUint16(at, true) : access.view.getUint32(at, true);
      if (value >= vertices) throw new ExchangeError("An index refers to a vertex the primitive does not have.");
      out[item] = value;
    }
    return out;
  }

  /** Where an accessor's elements are, checked against its buffer view and buffer. */
  #accessor(index: unknown, what: string): { view: DataView | undefined; offset: number; stride: number; count: number; type: string; componentType: number } {
    const accessors = list(this.json.accessors, "The accessor list");
    const accessor = record(accessors[integer(index, `The accessor of ${what.toLowerCase()}`, accessors.length - 1)], "An accessor");
    if (accessor.sparse !== undefined) throw new ExchangeError("Sparse accessors are not supported.");
    const count = integer(accessor.count, "An accessor's count", 1e9);
    const componentType = integer(accessor.componentType, "An accessor's component type", 1e6);
    const bytes = COMPONENT_BYTES[componentType];
    const size = typeof accessor.type === "string" ? TYPE_SIZES[accessor.type] : undefined;
    if (!bytes || !size) throw new ExchangeError("An accessor has an unknown type.");
    const element = bytes * size;
    if (accessor.bufferView === undefined) return { view: undefined, offset: 0, stride: element, count, type: accessor.type as string, componentType };
    const views = list(this.json.bufferViews, "The buffer view list");
    const bufferView = record(views[integer(accessor.bufferView, "A buffer view index", views.length - 1)], "A buffer view");
    const buffer = this.#buffer(bufferView.buffer);
    const start = bufferView.byteOffset === undefined ? 0 : integer(bufferView.byteOffset, "A buffer view's offset", 2 ** 53);
    const length = integer(bufferView.byteLength, "A buffer view's length", 2 ** 53);
    const stride = bufferView.byteStride === undefined ? element : integer(bufferView.byteStride, "A buffer view's stride", 252);
    const offset = accessor.byteOffset === undefined ? 0 : integer(accessor.byteOffset, "An accessor's offset", 2 ** 53);
    if (start + length > buffer.length || stride < element || (count > 0 && offset + stride * (count - 1) + element > length)) {
      throw new ExchangeError(`${what} reach past the end of their data.`);
    }
    return { view: new DataView(buffer.buffer, buffer.byteOffset + start, length), offset, stride, count, type: accessor.type as string, componentType };
  }

  #buffer(value: unknown): Uint8Array {
    const buffers = list(this.json.buffers, "The buffer list");
    const index = integer(value, "A buffer index", buffers.length - 1);
    const cached = this.#buffers.get(index);
    if (cached) return cached;
    const buffer = record(buffers[index], "A buffer");
    const length = integer(buffer.byteLength, "A buffer's length", 2 ** 53);
    let data: Uint8Array;
    if (buffer.uri === undefined) {
      if (index !== 0 || !this.bin) throw new ExchangeError("A buffer has no data.");
      data = this.bin;
    } else if (typeof buffer.uri === "string" && buffer.uri.startsWith("data:")) {
      data = dataUri(buffer.uri);
    } else {
      throw new ExchangeError(`The file keeps its data in ${String(buffer.uri)}, a separate file an import cannot reach. Export it as .glb, or as .gltf with embedded data.`);
    }
    if (data.length < length) throw new ExchangeError("A buffer is shorter than the file says.");
    this.#buffers.set(index, data);
    return data;
  }

  #material(material: Json): ImportedMaterial {
    const pbr = record(material.pbrMetallicRoughness ?? {}, "A material's metallic-roughness values");
    const base = numbers(pbr.baseColorFactor ?? [1, 1, 1, 1], 4, "A base colour");
    const metallic = number(pbr.metallicFactor ?? 1, "A metallic factor");
    const roughness = number(pbr.roughnessFactor ?? 1, "A roughness factor");
    const emissive = numbers(material.emissiveFactor ?? [0, 0, 0], 3, "An emissive colour");
    const extensions = record(material.extensions ?? {}, "A material's extensions");
    const specular = number(record(extensions.KHR_materials_specular ?? {}, "A specular extension").specularFactor ?? 1, "A specular factor");
    const clamp = (value: number) => Math.min(1, Math.max(0, value));
    const color = new Color().setRGB(clamp(base[0]!), clamp(base[1]!), clamp(base[2]!), LinearSRGBColorSpace);
    const brightest = Math.max(base[0]!, base[1]!, base[2]!, 1e-6);
    const name = typeof material.name === "string" ? material.name : "";
    const diffuse = `#${color.getHexString()}`;
    // Studio exports give objects without a material one named after their wire colour; that colour comes back as the wire colour.
    const wire = /^Color (#[0-9a-f]{6})$/i.exec(name)?.[1]?.toLowerCase();
    return {
      name, ...(wire === diffuse ? { wireColor: Number.parseInt(wire.slice(1), 16) } : {}),
      params: {
        diffuse, metalness: clamp(metallic) * 100, glossiness: (1 - clamp(roughness)) * 100,
        specular_level: clamp(specular) * 100, opacity: material.alphaMode === "BLEND" ? clamp(base[3]!) * 100 : 100,
        // Studio materials glow in their own colour, by a share of it.
        self_illumination: clamp(Math.max(...emissive) / brightest) * 100,
      },
    };
  }
}

function nodeMatrix(node: Json): Matrix4 {
  if (node.matrix !== undefined) return new Matrix4().fromArray(numbers(node.matrix, 16, "A node's matrix"));
  const t = numbers(node.translation ?? [0, 0, 0], 3, "A node's translation");
  const r = numbers(node.rotation ?? [0, 0, 0, 1], 4, "A node's rotation");
  const s = numbers(node.scale ?? [1, 1, 1], 3, "A node's scale");
  const turn = new Quaternion(r[0], r[1], r[2], r[3]);
  if (turn.lengthSq() === 0) throw new ExchangeError("A node has an invalid rotation.");
  return new Matrix4().compose(new Vector3(t[0], t[1], t[2]), turn.normalize(), new Vector3(s[0], s[1], s[2]));
}

/** Base64 data in a data: URI; other encodings are refused. */
function dataUri(uri: string): Uint8Array {
  const comma = uri.indexOf(",");
  if (comma < 0 || !uri.slice(0, comma).endsWith(";base64")) throw new ExchangeError("Embedded data must be base64.");
  let text: string;
  try {
    text = atob(uri.slice(comma + 1));
  } catch {
    throw new ExchangeError("Embedded data is not valid base64.");
  }
  const out = new Uint8Array(text.length);
  for (let at = 0; at < text.length; at += 1) out[at] = text.charCodeAt(at);
  return out;
}

function record(value: unknown, what: string): Json {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new ExchangeError(`${what} is malformed.`);
  return value as Json;
}

function list(value: unknown, what: string): unknown[] {
  if (value === undefined) return [];
  if (!Array.isArray(value)) throw new ExchangeError(`${what} is malformed.`);
  return value;
}

function integer(value: unknown, what: string, max: number): number {
  if (!Number.isSafeInteger(value) || (value as number) < 0 || (value as number) > max) throw new ExchangeError(`${what} is out of range.`);
  return value as number;
}

function number(value: unknown, what: string): number {
  if (typeof value !== "number" || !Number.isFinite(value)) throw new ExchangeError(`${what} is not a number.`);
  return value;
}

function numbers(value: unknown, length: number, what: string): number[] {
  if (!Array.isArray(value) || value.length !== length) throw new ExchangeError(`${what} is malformed.`);
  return value.map((item) => number(item, what));
}
