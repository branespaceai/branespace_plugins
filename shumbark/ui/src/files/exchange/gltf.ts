/**
 * glTF 2.0, as .glb or as .gltf with its data embedded: meshes (triangles, strips and fans) under their node
 * transforms, metallic-roughness materials as Studio materials, and perspective cameras. glTF is Y up and
 * measured in meters. The first animation moves the nodes it names, and skinned meshes come with their bones (as
 * dummies where nothing else stands for them) and their weights. Data in separate files, compressed or quantized
 * geometry, textures, morph targets and lights are not read. Each primitive becomes an object of its own, as it
 * has one material.
 */
import { Color, LinearSRGBColorSpace, Matrix4, Quaternion, Vector3 } from "three";
import { MAX_NODES } from "../../document/nodes";
import type { PolyMesh } from "../../geometry/mesh/polymesh";
import { AXES_MARK } from "./gltfWrite";
import {
  cleanName, ExchangeError, follows, MeshAssembler, VertexWelder, type ImportedMaterial, type ImportedModel, type ImportedObject, type ImportedSkin, type MovingMatrix,
} from "./model";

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

/** An animation sampler of one part of a node: key times in seconds, and values (three a key for cubic splines). */
interface Sampler { readonly times: Float32Array; readonly values: Float32Array; readonly interpolation: string; readonly size: number }
type Moves = Partial<Record<"translation" | "rotation" | "scale", Sampler>>;

/** Where a sampler stands at `t` seconds: held before its first key and after its last. */
function sample({ times, values, interpolation, size }: Sampler, t: number): number[] {
  const cubic = interpolation === "CUBICSPLINE";
  const value = (key: number, part = 1) => Array.from(values.subarray((key * (cubic ? 3 : 1) + (cubic ? part : 0)) * size, (key * (cubic ? 3 : 1) + (cubic ? part : 0) + 1) * size));
  const last = times.length - 1;
  if (t <= times[0]!) return value(0);
  if (t >= times[last]!) return value(last);
  let key = 0;
  while (key < last - 1 && times[key + 1]! <= t) key += 1;
  const span = times[key + 1]! - times[key]!, u = span > 0 ? (t - times[key]!) / span : 0;
  if (interpolation === "STEP") return value(key);
  const a = value(key), b = value(key + 1);
  if (cubic) {
    const out = value(key, 2), into = value(key + 1, 0), u2 = u * u, u3 = u2 * u;
    return a.map((p, at) => (2 * u3 - 3 * u2 + 1) * p + (u3 - 2 * u2 + u) * span * out[at]! + (-2 * u3 + 3 * u2) * b[at]! + (u3 - u2) * span * into[at]!);
  }
  if (size === 4) return new Quaternion(...a).slerp(new Quaternion(...b), u).toArray();
  return a.map((p, at) => p + (b[at]! - p) * u);
}

class GltfReader {
  readonly #objects: ImportedObject[] = [];
  readonly #notes = new Set<string>();
  readonly #buffers = new Map<number, Uint8Array>();
  readonly #primitives = new Map<string, { mesh: PolyMesh; welded: Int32Array; primitive: Json } | undefined>();
  /** The nodes the first animation moves; how long it runs; the nodes skins bend with; the object each node became. */
  readonly #moving = new Map<number, Moves>();
  #duration = 0;
  readonly #joints = new Set<number>();
  readonly #objectOf = new Map<number, number>();
  /** Skinned meshes with their bones still by node, until every node has become an object. */
  readonly #skinned: { object: number; joints: readonly number[]; skin: Omit<ImportedSkin, "joints"> }[] = [];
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
    for (const value of list(this.json.skins, "The skin list")) {
      for (const joint of list(record(value, "A skin").joints, "A skin's joints")) this.#joints.add(integer(joint, "A joint", nodes.length - 1));
    }
    this.#animation();
    for (const root of roots) this.#visit(integer(root, "A node index", nodes.length - 1), new Matrix4(), 0, new Set(), undefined, []);
    if (!this.#objects.some((object) => object.kind !== "dummy")) throw new ExchangeError("The file has no meshes to import.");
    // Each skin's bones by the objects their nodes became; a skin with a bone outside the scene arrives unbent.
    for (const { object, joints, skin } of this.#skinned) {
      const bones = joints.map((joint) => this.#objectOf.get(joint));
      if (bones.some((bone) => bone === undefined)) { this.#notes.add("A skin bends with nodes outside the scene: its mesh arrives in its rest pose."); continue; }
      this.#objects[object] = { ...this.#objects[object]!, skin: { ...skin, joints: bones as number[] } } as ImportedObject;
    }
    const materials = list(this.json.materials, "The material list").map((value) => this.#material(record(value, "A material")));
    if (list(this.json.textures, "The texture list").length > 0 || list(this.json.images, "The image list").length > 0) {
      this.#notes.add("Textures were left out; materials keep their colours.");
    }
    if (list(this.json.extensionsUsed, "The extensions used").includes("KHR_lights_punctual")) this.#notes.add("Lights were left out.");
    return { format, objects: this.#objects, materials, up: "y", notes: [...this.#notes], ...(this.#moving.size && this.#duration > 0 ? { duration: this.#duration } : {}) };
  }

  /** The first animation's samplers, by the node and part they move. */
  #animation(): void {
    const animations = list(this.json.animations, "The animation list");
    if (animations.length === 0) return;
    if (animations.length > 1) this.#notes.add(`Only the first of the file's ${animations.length} animations was read.`);
    const nodes = list(this.json.nodes, "The node list");
    const animation = record(animations[0], "An animation");
    const samplers = list(animation.samplers, "An animation's samplers").map((value) => record(value, "An animation sampler"));
    for (const value of list(animation.channels, "An animation's channels")) {
      const channel = record(value, "An animation channel");
      const target = record(channel.target, "An animation channel's target");
      if (target.node === undefined) continue;
      if (target.path === "weights") { this.#notes.add("Morph target animation was left out."); continue; }
      if (target.path !== "translation" && target.path !== "rotation" && target.path !== "scale") continue;
      const node = integer(target.node, "An animated node", nodes.length - 1);
      if (record(nodes[node], "A node").matrix !== undefined) continue;
      const sampler = samplers[integer(channel.sampler, "An animation sampler index", samplers.length - 1)]!;
      const interpolation = sampler.interpolation === undefined ? "LINEAR" : String(sampler.interpolation);
      if (interpolation !== "LINEAR" && interpolation !== "STEP" && interpolation !== "CUBICSPLINE") throw new ExchangeError("An animation sampler has an unknown interpolation.");
      const times = this.#components(sampler.input, "Animation times", "SCALAR"), values = this.#components(sampler.output, "Animation values", target.path === "rotation" ? "VEC4" : "VEC3");
      const size = target.path === "rotation" ? 4 : 3;
      if (!times || !values || times.length === 0 || values.length !== times.length * size * (interpolation === "CUBICSPLINE" ? 3 : 1)) {
        throw new ExchangeError("An animation's times and values do not match.");
      }
      if (times.some((time, at) => !(time >= 0) || (at > 0 && time < times[at - 1]!))) throw new ExchangeError("An animation's times do not run forward.");
      this.#moving.set(node, { ...this.#moving.get(node), [target.path]: { times, values, interpolation, size } });
      this.#duration = Math.max(this.#duration, times[times.length - 1]!);
    }
  }

  /** A node's own transform at `t` seconds of the animation. */
  #localAt(node: Json, index: number, t: number): Matrix4 {
    const moves = this.#moving.get(index);
    if (!moves) return nodeMatrix(node);
    const [x, y, z] = moves.translation ? sample(moves.translation, t) : numbers(node.translation ?? [0, 0, 0], 3, "A node's translation");
    const r = moves.rotation ? sample(moves.rotation, t) : numbers(node.rotation ?? [0, 0, 0, 1], 4, "A node's rotation");
    const [sx, sy, sz] = moves.scale ? sample(moves.scale, t) : numbers(node.scale ?? [1, 1, 1], 3, "A node's scale");
    const turn = new Quaternion(r[0], r[1], r[2], r[3]);
    return new Matrix4().compose(new Vector3(x, y, z), turn.lengthSq() > 0 ? turn.normalize() : turn.identity(), new Vector3(sx, sy, sz));
  }

  /** Reads a node and what hangs from it; `anchor` is the object its parent became, which its own objects hang from; `chain` the nodes above it. */
  #visit(index: number, parent: Matrix4, depth: number, path: ReadonlySet<number>, anchor: number | undefined, chain: readonly number[]): void {
    if (depth > MAX_DEPTH) throw new ExchangeError("The nodes are nested too deeply.");
    if (path.has(index)) throw new ExchangeError("The nodes contain each other in a loop.");
    if (++this.#visited > MAX_NODES) throw new ExchangeError(`The file has more than ${MAX_NODES} nodes.`);
    const nodes = list(this.json.nodes, "The node list");
    const node = record(nodes[index], "A node");
    const world = parent.clone().multiply(nodeMatrix(node));
    const line = [...chain, index];
    // Where the node stands at each moment, when it or a node above it moves.
    const worldAt: MovingMatrix | undefined = line.some((item) => this.#moving.has(item))
      ? (t) => line.reduce((matrix, item) => matrix.multiply(this.#localAt(record(nodes[item], "A node"), item, t)), new Matrix4()) : undefined;
    const moving = worldAt ? { worldAt } : {};
    const meshes = list(this.json.meshes, "The mesh list");
    let name = cleanName(typeof node.name === "string" ? node.name : undefined);
    // What the node shows, its mesh's primitives and its camera, gathered first: how many there are decides its place.
    const parts: ImportedObject[] = [];
    // A skinned mesh stands where its bones put it, its own node's transform ignored, as glTF has it.
    const skin = node.mesh === undefined || node.skin === undefined ? undefined : this.#skin(node.skin);
    const skinnedParts: { at: number; joints: readonly number[]; skin: Omit<ImportedSkin, "joints"> }[] = [];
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
        const weights = skin && this.#weights(built, skin.joints.length);
        if (weights) skinnedParts.push({ at: parts.length, joints: skin!.joints, skin: { inverse: skin!.inverse, ...weights } });
        parts.push({ kind: "mesh", name: primitives.length > 1 ? `${name} ${at + 1}` : name!, mesh: built.mesh, matrix: weights ? new Matrix4() : world,
          ...(material === undefined ? {} : { material }), ...(weights ? {} : moving) });
      });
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
          parts.push({ kind: "camera", name: name ?? cleanName(typeof camera.name === "string" ? camera.name : undefined) ?? "Camera", params: { fov }, matrix: world, ...moving });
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
    // One part stands for the node. Several, or none with children below (or as a bone of a skin), hang from a dummy
    // that does, as the node held them; the root a Studio export adds to turn its axes holds nothing of its own. A
    // skinned part stands at the top, where its bones place it.
    const axes = depth === 0 && parts.length === 0 && node.extras !== null && typeof node.extras === "object" && (node.extras as Json)[AXES_MARK] === true;
    const skinnedAt = new Set(skinnedParts.map((part) => part.at));
    const placed: number[] = [];
    let own = anchor;
    if (parts.length === 1) own = placed[0] = hang(parts[0]!, skinnedAt.has(0) ? undefined : anchor);
    else if (!axes && (parts.length > 1 || children.length > 0 || this.#joints.has(index))) {
      own = hang({ kind: "dummy", name: name ?? "", matrix: world, ...moving }, anchor);
      parts.forEach((part, at) => { placed[at] = hang(part, skinnedAt.has(at) ? undefined : own); });
    }
    if (own !== anchor && own !== undefined) this.#objectOf.set(index, own);
    for (const part of skinnedParts) this.#skinned.push({ object: placed[part.at]!, joints: part.joints, skin: part.skin });
    const inner = new Set(path).add(index);
    for (const child of children) this.#visit(integer(child, "A node index", nodes.length - 1), world, depth + 1, inner, own, line);
  }

  /** A skin's joints (as nodes) and their inverse bind matrices; undefined, with a note, for one with more bones than a skin holds. */
  #skin(value: unknown): { joints: number[]; inverse: Matrix4[] } | undefined {
    const skins = list(this.json.skins, "The skin list");
    const skin = record(skins[integer(value, "A skin index", skins.length - 1)], "A skin");
    const joints = list(skin.joints, "A skin's joints").map((joint) => integer(joint, "A joint", list(this.json.nodes, "The node list").length - 1));
    if (joints.length === 0 || joints.length > 256) { this.#notes.add("A skin with no bones, or more than 256, was left out: its mesh arrives in its rest pose."); return undefined; }
    const matrices = skin.inverseBindMatrices === undefined ? undefined : this.#components(skin.inverseBindMatrices, "Inverse bind matrices", "MAT4");
    if (matrices && matrices.length !== joints.length * 16) throw new ExchangeError("A skin has as many inverse bind matrices as it has joints.");
    return { joints, inverse: joints.map((_, at) => (matrices ? new Matrix4().fromArray(Array.from(matrices.subarray(at * 16, at * 16 + 16))) : new Matrix4())) };
  }

  /** The four bones and shares of each vertex of a built primitive, from its first glTF vertex; undefined when it has none. */
  #weights(built: { mesh: PolyMesh; welded: Int32Array; primitive: Json }, joints: number): { bones: Uint16Array; amounts: Float32Array } | undefined {
    const attributes = record(built.primitive.attributes, "A primitive's attributes");
    if (attributes.JOINTS_0 === undefined || attributes.WEIGHTS_0 === undefined) return undefined;
    const which = this.#components(attributes.JOINTS_0, "Joints", "VEC4"), shares = this.#components(attributes.WEIGHTS_0, "Weights", "VEC4");
    if (!which || !shares || which.length !== shares.length || which.length !== built.welded.length * 4) throw new ExchangeError("A skinned primitive's joints and weights do not match its vertices.");
    const count = built.mesh.positions.length / 3;
    const bones = new Uint16Array(count * 4), amounts = new Float32Array(count * 4), done = new Uint8Array(count);
    built.welded.forEach((vertex, source) => {
      if (vertex < 0 || done[vertex]) return;
      done[vertex] = 1;
      let sum = 0;
      for (let slot = 0; slot < 4; slot += 1) {
        const bone = which[source * 4 + slot]!, share = Math.max(0, shares[source * 4 + slot]!);
        if (!Number.isInteger(bone) || bone >= joints) throw new ExchangeError("A vertex names a joint its skin does not have.");
        bones[vertex * 4 + slot] = bone;
        amounts[vertex * 4 + slot] = share;
        sum += share;
      }
      for (let slot = 0; slot < 4; slot += 1) amounts[vertex * 4 + slot] = sum > 0 ? amounts[vertex * 4 + slot]! / sum : slot === 0 ? 1 : 0;
    });
    return { bones, amounts };
  }

  /** An accessor of `type` as numbers: floats as they are, normalized integers as fractions, other integers as whole numbers. */
  #components(index: unknown, what: string, type: string): Float32Array | undefined {
    const access = this.#accessor(index, what);
    if (access.type !== type) throw new ExchangeError(`${what} are stored as ${access.type}, not ${type}.`);
    const size = TYPE_SIZES[type]!, bytes = COMPONENT_BYTES[access.componentType]!;
    const accessor = record(list(this.json.accessors, "The accessor list")[index as number], "An accessor");
    const normalized = accessor.normalized === true;
    const out = new Float32Array(access.count * size);
    for (let item = 0; item < access.count; item += 1) {
      for (let part = 0; part < size; part += 1) {
        const at = access.offset + item * access.stride + part * bytes;
        const view = access.view;
        let value = 0;
        if (view) {
          switch (access.componentType) {
            case 5126: value = view.getFloat32(at, true); break;
            case 5120: value = normalized ? Math.max(view.getInt8(at) / 127, -1) : view.getInt8(at); break;
            case 5121: value = normalized ? view.getUint8(at) / 255 : view.getUint8(at); break;
            case 5122: value = normalized ? Math.max(view.getInt16(at, true) / 32767, -1) : view.getInt16(at, true); break;
            case 5123: value = normalized ? view.getUint16(at, true) / 65535 : view.getUint16(at, true); break;
            default: value = view.getUint32(at, true);
          }
        }
        if (!Number.isFinite(value)) throw new ExchangeError(`${what} include a value that is not a number.`);
        out[item * size + part] = value;
      }
    }
    return out;
  }

  /** One primitive as a welded polygon mesh, with the mesh vertex each glTF vertex became (-1 for unused); undefined for points and lines. */
  #primitive(primitive: Json, name: string): { mesh: PolyMesh; welded: Int32Array; primitive: Json } | undefined {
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
    return mesh.faces > 0 ? { mesh: mesh.build(), welded, primitive } : undefined;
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
