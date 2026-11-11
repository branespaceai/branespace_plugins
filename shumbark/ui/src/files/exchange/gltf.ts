/**
 * glTF 2.0, as .glb or as .gltf with its data embedded: meshes (triangles, strips and fans) under their node
 * transforms, metallic-roughness materials as Studio materials with their textures as bitmap maps (and the clear
 * coat, sheen, transmission, volume and IOR extensions), and perspective cameras. glTF is Y up and measured in
 * meters. The first texture coordinates come with their meshes, as an Unwrap UVW's, v turned up as the Studio's
 * maps read it. The first animation moves the nodes it names, skinned meshes come with their bones (as dummies
 * where nothing else stands for them) and their weights, and morph targets become a Morph's channels with their
 * weights and how those move. Data in separate files, compressed or quantized geometry, compressed textures and
 * lights are not read; an animation channel, a skin or morph targets the reader cannot read are left out with a
 * note. Each primitive becomes an object of its own, as it has one material.
 */
import { Color, LinearSRGBColorSpace, Matrix4, Quaternion, Vector3 } from "three";
import { MAX_NODES } from "../../document/nodes";
import { UV_LIMIT } from "../../geometry/uv/unwrap";
import type { ParamValue, ParamValues } from "../../geometry/objects/params";
import { hexDigest, imageName, imageType, MAX_IMAGE_BYTES, type MapImage } from "../../textures/images";
import { newMap, type MapSlot, type MaterialMap } from "../../textures/maps";
import { MAX_MESH_VERTICES } from "../scene/meshes";
import { sha256Portable } from "../scene/sha256";
import { MORPH_CHANNELS } from "../../geometry/modifiers/morph";
import type { PolyMesh } from "../../geometry/mesh/polymesh";
import { AXES_MARK } from "./gltfWrite";
import {
  cleanName, ExchangeError, follows, MeshAssembler, VertexWelder, type ImportedMaterial, type ImportedMesh, type ImportedModel, type ImportedMorph, type ImportedObject,
  type ImportedSkin, type MovingMatrix,
} from "./model";

const GLB_MAGIC = 0x46546c67;
const JSON_CHUNK = 0x4e4f534a;
const BIN_CHUNK = 0x004e4942;
const MAX_DEPTH = 64;
/** Required extensions that change only how materials look, which an import may leave out. */
const IGNORABLE = new Set([
  "KHR_materials_emissive_strength", "KHR_materials_specular", "KHR_materials_ior", "KHR_materials_unlit", "KHR_texture_transform", "KHR_lights_punctual",
  "KHR_materials_clearcoat", "KHR_materials_sheen", "KHR_materials_transmission", "KHR_materials_volume",
]);
/** Required extensions the reader reads: WebP pictures, which a file without a fallback picture must require. */
const READABLE = new Set(["EXT_texture_webp"]);
const COMPONENT_BYTES: Readonly<Record<number, number>> = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const TYPE_SIZES: Readonly<Record<string, number>> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT2: 4, MAT3: 9, MAT4: 16 };

type Json = Readonly<Record<string, unknown>>;

const clamp = (value: number) => Math.min(1, Math.max(0, value));
/** A linear colour, as glTF keeps them, as the sRGB hex a Studio material holds. */
const linearHex = (rgb: readonly number[]) => `#${new Color().setRGB(clamp(rgb[0]!), clamp(rgb[1]!), clamp(rgb[2]!), LinearSRGBColorSpace).getHexString()}`;

export const isGlb = (bytes: Uint8Array) => bytes.length >= 12 && dataView(bytes).getUint32(0, true) === GLB_MAGIC;
const dataView = (bytes: Uint8Array) => new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);

export function readGltf(bytes: Uint8Array, fallbackName: string): ImportedModel {
  const binary = isGlb(bytes);
  const { json, bin } = binary ? splitGlb(bytes) : { json: parseJson(new TextDecoder().decode(bytes)), bin: undefined };
  const asset = record(json.asset, "The asset description");
  if (typeof asset.version !== "string" || !/^2\./.test(asset.version)) throw new ExchangeError("Only glTF 2.0 files can be imported.");
  const required = list(json.extensionsRequired, "The required extensions").map(String).filter((name) => !IGNORABLE.has(name) && !READABLE.has(name));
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

/**
 * An animation sampler of one part of a node: key times in seconds, and values (three a key for cubic splines),
 * `size` numbers a key; `turn` for rotations, which go by slerp.
 */
interface Sampler { readonly times: Float32Array; readonly values: Float32Array; readonly interpolation: string; readonly size: number; readonly turn: boolean }
type Moves = Partial<Record<"translation" | "rotation" | "scale", Sampler>>;

/**
 * Where a sampler stands at `t` seconds: held before its first key and after its last. Key times are 32-bit
 * floats, so a moment within a millionth of a second of a key has reached it.
 */
function sample({ times, values, interpolation, size, turn }: Sampler, t: number): number[] {
  const cubic = interpolation === "CUBICSPLINE";
  const value = (key: number, part = 1) => Array.from(values.subarray((key * (cubic ? 3 : 1) + (cubic ? part : 0)) * size, (key * (cubic ? 3 : 1) + (cubic ? part : 0) + 1) * size));
  const last = times.length - 1, reach = t + 1e-6 * Math.max(1, Math.abs(t));
  if (last === 0 || t <= times[0]!) return value(0);
  if (reach >= times[last]!) return value(last);
  // The last key reached, found by halves.
  let key = 0, after = last;
  while (after - key > 1) {
    const middle = (key + after) >> 1;
    if (times[middle]! <= reach) key = middle;
    else after = middle;
  }
  const span = times[key + 1]! - times[key]!, u = span > 0 ? Math.min(1, Math.max(0, (t - times[key]!) / span)) : 0;
  if (interpolation === "STEP") return value(key);
  const a = value(key), b = value(key + 1);
  if (cubic) {
    const out = value(key, 2), into = value(key + 1, 0), u2 = u * u, u3 = u2 * u;
    return a.map((p, at) => (2 * u3 - 3 * u2 + 1) * p + (u3 - 2 * u2 + u) * span * out[at]! + (-2 * u3 + 3 * u2) * b[at]! + (u3 - u2) * span * into[at]!);
  }
  if (turn) return new Quaternion(...a).slerp(new Quaternion(...b), u).toArray();
  return a.map((p, at) => p + (b[at]! - p) * u);
}

/** A primitive as read: its welded mesh, the mesh vertex each glTF vertex became, and its morph targets' moves per mesh vertex. */
interface Built { readonly mesh: PolyMesh; readonly welded: Int32Array; readonly primitive: Json; readonly moves?: readonly Float32Array[] }
/** Where a skinned part would stand without its skin: its node's place, the object standing for its node, how it moves. */
interface Home { readonly world: Matrix4; readonly parent: number | undefined; readonly moving: { readonly worldAt?: MovingMatrix } }

/** One component of an accessor: a float as it is, a normalized integer as a fraction, another integer as a whole number. */
function component(view: DataView, at: number, type: number, normalized: boolean, what: string): number {
  let value: number;
  switch (type) {
    case 5126: value = view.getFloat32(at, true); break;
    case 5120: value = normalized ? Math.max(view.getInt8(at) / 127, -1) : view.getInt8(at); break;
    case 5121: value = normalized ? view.getUint8(at) / 255 : view.getUint8(at); break;
    case 5122: value = normalized ? Math.max(view.getInt16(at, true) / 32767, -1) : view.getInt16(at, true); break;
    case 5123: value = normalized ? view.getUint16(at, true) / 65535 : view.getUint16(at, true); break;
    default: value = view.getUint32(at, true);
  }
  if (!Number.isFinite(value)) throw new ExchangeError(`${what} include a value that is not a number.`);
  return value;
}

class GltfReader {
  readonly #objects: ImportedObject[] = [];
  /** Elements declared by accessors without data, which cost a file nothing (see #accessor). */
  #unbacked = 0;
  readonly #notes = new Set<string>();
  readonly #buffers = new Map<number, Uint8Array>();
  readonly #images = new Map<number, MapImage | undefined>();
  readonly #primitives = new Map<string, Built | undefined>();
  /** The nodes the first animation moves, and those whose morph weights it moves; how long it runs; the nodes skins bend with; the object each node became. */
  readonly #moving = new Map<number, Moves>();
  readonly #weighing = new Map<number, Sampler>();
  #duration = 0;
  readonly #joints = new Set<number>();
  readonly #objectOf = new Map<number, number>();
  /**
   * Skinned meshes with their bones still by node, until every node has become an object, and where each would
   * stand without its skin.
   */
  readonly #skinned: { object: number; joints: readonly number[]; skin: Omit<ImportedSkin, "joints">; home: Home }[] = [];
  #visited = 0;
  /** How often each node was reached, and where nodes stood at the last moment asked (each node worked out once a moment). */
  readonly #reached = new Map<number, number>();
  #worlds = { t: Number.NaN, at: new Map<number, Matrix4>() };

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
    // Each skin's bones by the objects their nodes became; a skin with a bone outside the scene arrives unbent,
    // where its node stands.
    for (const { object, joints, skin, home } of this.#skinned) {
      const bones = joints.map((joint) => this.#objectOf.get(joint));
      if (bones.some((bone) => bone === undefined)) {
        this.#notes.add("A skin bends with nodes outside the scene: its mesh arrives in its rest pose.");
        const { parent: _, ...unbent } = this.#objects[object] as ImportedMesh;
        this.#objects[object] = { ...unbent, matrix: home.world, ...(home.parent === undefined ? {} : { parent: home.parent }), ...home.moving };
        continue;
      }
      this.#objects[object] = { ...this.#objects[object]!, skin: { ...skin, joints: bones as number[] } } as ImportedObject;
    }
    const materials = list(this.json.materials, "The material list").map((value) => this.#material(record(value, "A material")));
    if (list(this.json.extensionsUsed, "The extensions used").includes("KHR_lights_punctual")) this.#notes.add("Lights were left out.");
    // A clip of one moment still poses what it names.
    return { format, objects: this.#objects, materials, up: "y", notes: [...this.#notes], ...(this.#moving.size || this.#weighing.size ? { duration: this.#duration } : {}) };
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
      try {
        this.#channel(record(value, "An animation channel"), samplers, nodes);
      } catch (error) {
        if (!(error instanceof ExchangeError)) throw error;
        this.#notes.add(`Animation channels the reader could not read were left out (${error.message})`);
      }
    }
  }

  /** One channel of the animation: the sampler of a node's translation, rotation, scale or morph weights. */
  #channel(channel: Json, samplers: readonly Json[], nodes: readonly unknown[]): void {
    const target = record(channel.target, "An animation channel's target");
    const path = target.path;
    if (target.node === undefined || (path !== "translation" && path !== "rotation" && path !== "scale" && path !== "weights")) return;
    const node = integer(target.node, "An animated node", nodes.length - 1);
    if (path !== "weights" && record(nodes[node], "A node").matrix !== undefined) {
      this.#notes.add("The animation of nodes placed by a matrix was left out.");
      return;
    }
    const sampler = samplers[integer(channel.sampler, "An animation sampler index", samplers.length - 1)]!;
    const interpolation = sampler.interpolation === undefined ? "LINEAR" : String(sampler.interpolation);
    if (interpolation !== "LINEAR" && interpolation !== "STEP" && interpolation !== "CUBICSPLINE") throw new ExchangeError("An animation sampler has an unknown interpolation.");
    const times = this.#components(sampler.input, "Animation times", "SCALAR");
    if (!times || times.length === 0) throw new ExchangeError("An animation has no key times.");
    if (times.some((time, at) => !(time >= 0) || (at > 0 && time < times[at - 1]!))) throw new ExchangeError("An animation's times do not run forward.");
    const per = times.length * (interpolation === "CUBICSPLINE" ? 3 : 1);
    if (path === "weights") {
      // As many weights a key as the node's mesh has targets.
      const values = this.#components(sampler.output, "Morph weights", "SCALAR");
      if (!values || values.length === 0 || values.length % per !== 0) throw new ExchangeError("An animation's times and values do not match.");
      this.#weighing.set(node, { times, values, interpolation, size: values.length / per, turn: false });
    } else {
      const size = path === "rotation" ? 4 : 3;
      const values = this.#components(sampler.output, "Animation values", size === 4 ? "VEC4" : "VEC3");
      if (!values || values.length !== per * size) throw new ExchangeError("An animation's times and values do not match.");
      this.#moving.set(node, { ...this.#moving.get(node), [path]: { times, values, interpolation, size, turn: size === 4 } });
    }
    this.#duration = Math.max(this.#duration, times[times.length - 1]!);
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

  /** Where the last node of `line` (a node and those above it, top first) stands at `t` seconds. */
  #worldAt(line: readonly number[], t: number): Matrix4 {
    if (this.#worlds.t !== t) this.#worlds = { t, at: new Map() };
    const nodes = list(this.json.nodes, "The node list");
    // Each node once a moment, unless the file hangs it from two parents (which glTF does not allow).
    const keep = line.every((item) => this.#reached.get(item) === 1);
    let world = new Matrix4();
    for (const item of line) {
      const known = keep ? this.#worlds.at.get(item) : undefined;
      world = known ?? world.clone().multiply(this.#localAt(record(nodes[item], "A node"), item, t));
      if (keep && !known) this.#worlds.at.set(item, world);
    }
    return world.clone();
  }

  /** Reads a node and what hangs from it; `anchor` is the object its parent became, which its own objects hang from; `chain` the nodes above it. */
  #visit(index: number, parent: Matrix4, depth: number, path: ReadonlySet<number>, anchor: number | undefined, chain: readonly number[]): void {
    if (depth > MAX_DEPTH) throw new ExchangeError("The nodes are nested too deeply.");
    if (path.has(index)) throw new ExchangeError("The nodes contain each other in a loop.");
    if (++this.#visited > MAX_NODES) throw new ExchangeError(`The file has more than ${MAX_NODES} nodes.`);
    this.#reached.set(index, (this.#reached.get(index) ?? 0) + 1);
    const nodes = list(this.json.nodes, "The node list");
    const node = record(nodes[index], "A node");
    const world = parent.clone().multiply(nodeMatrix(node));
    const line = [...chain, index];
    // Where the node stands at each moment, when it or a node above it moves.
    const worldAt: MovingMatrix | undefined = line.some((item) => this.#moving.has(item)) ? (t) => this.#worldAt(line, t) : undefined;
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
        const morph = built.moves ? { morph: this.#morphOf(mesh, node, index, built.moves) } : {};
        parts.push({ kind: "mesh", name: primitives.length > 1 ? `${name} ${at + 1}` : name!, mesh: built.mesh, matrix: weights ? new Matrix4() : world,
          ...(material === undefined ? {} : { material }), ...(weights ? {} : moving), ...morph });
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
      // Nodes may share meshes, so a small file can make many objects: no more than a scene holds.
      if (this.#objects.length >= MAX_NODES) throw new ExchangeError(`The file makes more than ${MAX_NODES} objects.`);
      this.#objects.push(from === undefined ? object : { ...object, parent: from });
      return this.#objects.length - 1;
    };
    // One part stands for the node. Several, or none with children below (or as a bone of a skin), hang from a dummy
    // that does, as the node held them; the root a Studio export adds to turn its axes holds nothing of its own. A
    // skinned part stands at the top, where its bones place it, so it never stands for its node: a dummy does when
    // anything hangs from the node or bends with it.
    const axes = depth === 0 && parts.length === 0 && node.extras !== null && typeof node.extras === "object" && (node.extras as Json)[AXES_MARK] === true;
    const skinnedAt = new Set(skinnedParts.map((part) => part.at));
    const placed: number[] = [];
    let own = anchor;
    if (parts.length === 1 && !skinnedAt.has(0)) own = placed[0] = hang(parts[0]!, anchor);
    else if (!axes && (parts.length > 1 || children.length > 0 || this.#joints.has(index))) {
      own = hang({ kind: "dummy", name: name ?? "", matrix: world, ...moving }, anchor);
      parts.forEach((part, at) => { placed[at] = hang(part, skinnedAt.has(at) ? undefined : own); });
    } else parts.forEach((part, at) => { placed[at] = hang(part, skinnedAt.has(at) ? undefined : anchor); });
    if (own !== anchor && own !== undefined) this.#objectOf.set(index, own);
    for (const part of skinnedParts) this.#skinned.push({ object: placed[part.at]!, joints: part.joints, skin: part.skin, home: { world, parent: own, moving } });
    const inner = new Set(path).add(index);
    for (const child of children) this.#visit(integer(child, "A node index", nodes.length - 1), world, depth + 1, inner, own, line);
  }

  /** A skin's joints (as nodes) and their inverse bind matrices; undefined, with a note, for one with more bones than a skin holds or that cannot be read. */
  #skin(value: unknown): { joints: number[]; inverse: Matrix4[] } | undefined {
    try {
      const skins = list(this.json.skins, "The skin list");
      const skin = record(skins[integer(value, "A skin index", skins.length - 1)], "A skin");
      const joints = list(skin.joints, "A skin's joints").map((joint) => integer(joint, "A joint", list(this.json.nodes, "The node list").length - 1));
      if (joints.length === 0 || joints.length > 256) { this.#notes.add("A skin with no bones, or more than 256, was left out: its mesh arrives in its rest pose."); return undefined; }
      const matrices = skin.inverseBindMatrices === undefined ? undefined : this.#components(skin.inverseBindMatrices, "Inverse bind matrices", "MAT4");
      if (matrices && matrices.length !== joints.length * 16) throw new ExchangeError("its inverse bind matrices do not match its joints");
      return { joints, inverse: joints.map((_, at) => (matrices ? new Matrix4().fromArray(Array.from(matrices.subarray(at * 16, at * 16 + 16))) : new Matrix4())) };
    } catch (error) {
      if (!(error instanceof ExchangeError)) throw error;
      this.#notes.add(`A skin could not be read (${error.message}): its mesh arrives in its rest pose.`);
      return undefined;
    }
  }

  /** The four bones and shares of each vertex of a built primitive, from its first glTF vertex; undefined when it has none, or when they cannot be read. */
  #weights(built: Built, joints: number): { bones: Uint16Array; amounts: Float32Array } | undefined {
    const attributes = record(built.primitive.attributes, "A primitive's attributes");
    if (attributes.JOINTS_0 === undefined || attributes.WEIGHTS_0 === undefined) return undefined;
    if (attributes.JOINTS_1 !== undefined || attributes.WEIGHTS_1 !== undefined) this.#notes.add("Bones past the first four of a vertex were left out; its four shares were scaled to make up the whole.");
    try {
      return this.#shares(built, joints, attributes);
    } catch (error) {
      if (!(error instanceof ExchangeError)) throw error;
      this.#notes.add(`A skinned primitive's bones could not be read (${error.message}): its mesh arrives in its rest pose.`);
      return undefined;
    }
  }

  #shares(built: Built, joints: number, attributes: Json): { bones: Uint16Array; amounts: Float32Array } {
    const which = this.#components(attributes.JOINTS_0, "Joints", "VEC4"), shares = this.#components(attributes.WEIGHTS_0, "Weights", "VEC4");
    if (!which || !shares || which.length !== shares.length || which.length !== built.welded.length * 4) throw new ExchangeError("its joints and weights do not match its vertices");
    const count = built.mesh.positions.length / 3;
    const bones = new Uint16Array(count * 4), amounts = new Float32Array(count * 4), done = new Uint8Array(count);
    built.welded.forEach((vertex, source) => {
      if (vertex < 0 || done[vertex]) return;
      done[vertex] = 1;
      let sum = 0;
      for (let slot = 0; slot < 4; slot += 1) {
        const bone = which[source * 4 + slot]!, share = Math.max(0, shares[source * 4 + slot]!);
        if (!Number.isInteger(bone) || bone >= joints) throw new ExchangeError("a vertex names a joint its skin does not have");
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
    if (access.view) {
      for (let item = 0; item < access.count; item += 1) {
        for (let part = 0; part < size; part += 1) out[item * size + part] = component(access.view, access.offset + item * access.stride + part * bytes, access.componentType, normalized, what);
      }
    }
    this.#sparse(accessor, out, size, access.componentType, normalized, what);
    return out;
  }

  /** A sparse accessor's own values written over those its buffer view (or zeros, without one) gives. */
  #sparse(accessor: Json, out: Float32Array, size: number, type: number, normalized: boolean, what: string): void {
    if (accessor.sparse === undefined) return;
    const sparse = record(accessor.sparse, "A sparse accessor");
    const elements = out.length / size;
    const count = integer(sparse.count, "A sparse accessor's count", elements);
    const indices = record(sparse.indices, "A sparse accessor's indices"), values = record(sparse.values, "A sparse accessor's values");
    const indexType = integer(indices.componentType, "A sparse accessor's index type", 1e6);
    if (indexType !== 5121 && indexType !== 5123 && indexType !== 5125) throw new ExchangeError("A sparse accessor's indices are stored in a form glTF does not allow.");
    const where = this.#region(indices, count * COMPONENT_BYTES[indexType]!, what);
    const bytes = COMPONENT_BYTES[type]!, from = this.#region(values, count * size * bytes, what);
    for (let item = 0; item < count; item += 1) {
      const element = indexType === 5121 ? where.getUint8(item) : indexType === 5123 ? where.getUint16(item * 2, true) : where.getUint32(item * 4, true);
      if (element >= elements) throw new ExchangeError(`${what} replace an element they do not have.`);
      for (let part = 0; part < size; part += 1) out[element * size + part] = component(from, (item * size + part) * bytes, type, normalized, what);
    }
  }

  /** The `length` bytes of a sparse accessor's indices or values: in their buffer view, from their offset. */
  #region(part: Json, length: number, what: string): DataView {
    const views = list(this.json.bufferViews, "The buffer view list");
    const bufferView = record(views[integer(part.bufferView, "A buffer view index", views.length - 1)], "A buffer view");
    const buffer = this.#buffer(bufferView.buffer);
    const start = bufferView.byteOffset === undefined ? 0 : integer(bufferView.byteOffset, "A buffer view's offset", 2 ** 53);
    const size = integer(bufferView.byteLength, "A buffer view's length", 2 ** 53);
    const offset = part.byteOffset === undefined ? 0 : integer(part.byteOffset, "A sparse accessor's offset", 2 ** 53);
    if (offset + length > size || start + size > buffer.length) throw new ExchangeError(`${what} reach past the end of their data.`);
    return new DataView(buffer.buffer, buffer.byteOffset + start + offset, length);
  }

  /**
   * One primitive as a welded polygon mesh, with the mesh vertex each glTF vertex became (-1 for unused) and its morph
   * targets' moves per mesh vertex; undefined for points and lines. Vertices weld where they stand together and every
   * target moves them alike, so those that part in a target (lips, say) stay apart.
   */
  #primitive(primitive: Json, name: string): Built | undefined {
    const mode = primitive.mode === undefined ? 4 : integer(primitive.mode, "A primitive's mode", 6);
    if (mode < 4) { this.#notes.add("Points and lines were left out."); return undefined; }
    const attributes = record(primitive.attributes, "A primitive's attributes");
    if (attributes.POSITION === undefined) return undefined;
    const positions = this.#floats(attributes.POSITION, "Positions");
    if (!positions) throw new ExchangeError(`${name} stores its positions in a form this release cannot read.`);
    const count = positions.length / 3;
    const moves = this.#targets(primitive, count);
    const normals = attributes.NORMAL === undefined ? undefined : this.#floats(attributes.NORMAL, "Normals");
    const texcoords = attributes.TEXCOORD_0 === undefined ? undefined : this.#texcoords(attributes.TEXCOORD_0, count);
    const indices = primitive.indices === undefined ? Uint32Array.from({ length: count }, (_, at) => at) : this.#indices(primitive.indices, count);
    const mesh = new MeshAssembler(name);
    const welder = new VertexWelder(mesh);
    const welded = new Int32Array(count).fill(-1);
    // The glTF vertex each mesh vertex was made from, and the mesh vertices made apart from one that move otherwise.
    const firstOf = new Map<number, number>(), apart = new Map<number, number[]>();
    const alike = (a: number, b: number) => moves.every((move) => move[a * 3] === move[b * 3] && move[a * 3 + 1] === move[b * 3 + 1] && move[a * 3 + 2] === move[b * 3 + 2]);
    const weld = (vertex: number) => {
      if (welded[vertex]! >= 0) return welded[vertex]!;
      const x = positions[vertex * 3]!, y = positions[vertex * 3 + 1]!, z = positions[vertex * 3 + 2]!;
      let at = welder.index(x, y, z);
      const first = firstOf.get(at);
      if (first === undefined) firstOf.set(at, vertex);
      else if (!alike(first, vertex)) {
        const others = apart.get(at) ?? [];
        let other = others.find((item) => alike(firstOf.get(item)!, vertex));
        if (other === undefined) {
          other = mesh.vertex(x, y, z);
          firstOf.set(other, vertex);
          apart.set(at, [...others, other]);
        }
        at = other;
      }
      welded[vertex] = at;
      return at;
    };
    const face = [0, 0, 0], uv = new Float32Array(6);
    const a = new Vector3(), b = new Vector3(), c = new Vector3();
    const add = (i: number, j: number, k: number) => {
      a.fromArray(positions, i * 3); b.fromArray(positions, j * 3); c.fromArray(positions, k * 3);
      const n = b.sub(a).cross(c.sub(a));
      const flat = !normals || [i, j, k].every((v) => follows(n.x, n.y, n.z, normals[v * 3]!, normals[v * 3 + 1]!, normals[v * 3 + 2]!));
      face[0] = weld(i); face[1] = weld(j); face[2] = weld(k);
      // glTF's v runs down its pictures; the Studio's maps read them with v running up.
      if (texcoords) [i, j, k].forEach((vertex, corner) => { uv[corner * 2] = texcoords[vertex * 2]!; uv[corner * 2 + 1] = 1 - texcoords[vertex * 2 + 1]!; });
      mesh.face(face, 3, flat ? 0 : 1, texcoords ? uv : undefined);
    };
    if (mode === 4) for (let at = 0; at + 2 < indices.length; at += 3) add(indices[at]!, indices[at + 1]!, indices[at + 2]!);
    else if (mode === 5) for (let at = 0; at + 2 < indices.length; at += 1) {
      // Every other strip triangle turns the other way.
      if (at % 2 === 0) add(indices[at]!, indices[at + 1]!, indices[at + 2]!); else add(indices[at + 1]!, indices[at]!, indices[at + 2]!);
    }
    else for (let at = 1; at + 1 < indices.length; at += 1) add(indices[0]!, indices[at]!, indices[at + 1]!);
    if (mesh.faces === 0) return undefined;
    const built = mesh.build();
    const vertices = built.positions.length / 3;
    const perVertex = moves.map((move) => {
      const out = new Float32Array(vertices * 3);
      welded.forEach((vertex, source) => { if (vertex >= 0) out.set(move.subarray(source * 3, source * 3 + 3), vertex * 3); });
      return out;
    });
    return { mesh: built, welded, primitive, ...(perVertex.length ? { moves: perVertex } : {}) };
  }

  /** A primitive's first texture coordinates, u and v a vertex; none, with a note, when they cannot be read. */
  #texcoords(index: unknown, count: number): Float32Array | undefined {
    try {
      const values = this.#components(index, "Texture coordinates", "VEC2");
      if (values && values.length === count * 2 && values.every(Number.isFinite)) {
        // A scene file keeps coordinates within a million of the origin, and v turns into 1 - v on the way in.
        if (values.every((value) => Math.abs(value) <= UV_LIMIT - 1)) return values;
        this.#notes.add("Texture coordinates beyond a million were left out.");
        return undefined;
      }
    } catch (error) {
      if (!(error instanceof ExchangeError)) throw error;
    }
    this.#notes.add("Texture coordinates the reader could not read were left out.");
    return undefined;
  }

  /** A primitive's morph targets as how far each glTF vertex moves; none, with a note, when they cannot be read. */
  #targets(primitive: Json, count: number): Float32Array[] {
    try {
      return list(primitive.targets, "A primitive's morph targets").map((value) => {
        const target = record(value, "A morph target");
        if (target.POSITION === undefined) return new Float32Array(count * 3);
        const moves = this.#components(target.POSITION, "Morph target positions", "VEC3");
        if (!moves || moves.length !== count * 3) throw new ExchangeError("a morph target has other vertices than its primitive");
        return moves;
      });
    } catch (error) {
      if (!(error instanceof ExchangeError)) throw error;
      this.#notes.add(`Morph targets the reader could not read were left out (${error.message}).`);
      return [];
    }
  }

  /**
   * A mesh's morph targets with their names (from the mesh's extras, as exporters write them) and weights (the node's,
   * else the mesh's), and how the animation moves the weights.
   */
  #morphOf(mesh: Json, node: Json, index: number, moves: readonly Float32Array[]): ImportedMorph {
    const extras = mesh.extras !== null && typeof mesh.extras === "object" && !Array.isArray(mesh.extras) ? mesh.extras as Json : {};
    const names: unknown[] = Array.isArray(extras.targetNames) ? extras.targetNames : [];
    if (moves.length > MORPH_CHANNELS) this.#notes.add(`Morph targets past the first ${MORPH_CHANNELS} of a mesh were left out.`);
    const kept = Math.min(moves.length, MORPH_CHANNELS);
    const given = node.weights ?? mesh.weights;
    let weights = moves.map(() => 0);
    if (given !== undefined) {
      try {
        weights = numbers(given, moves.length, "Morph weights");
      } catch (error) {
        if (!(error instanceof ExchangeError)) throw error;
        this.#notes.add("Morph weights that do not match their targets were left out.");
      }
    }
    const sampler = this.#weighing.get(index);
    if (sampler && sampler.size !== moves.length) this.#notes.add("Morph weight animation that does not match its targets was left out.");
    return {
      names: Array.from({ length: kept }, (_, at) => cleanName(typeof names[at] === "string" ? names[at] as string : undefined) ?? `Target ${at + 1}`),
      deltas: moves.slice(0, kept), weights: weights.slice(0, kept),
      ...(sampler && sampler.size === moves.length ? { weightsAt: (t: number) => sample(sampler, t).slice(0, kept) } : {}),
    };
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
    this.#sparse(record(list(this.json.accessors, "The accessor list")[index as number], "An accessor"), out, 3, 5126, false, what);
    return out;
  }

  #indices(index: unknown, vertices: number): Uint32Array {
    const access = this.#accessor(index, "Indices");
    if (access.sparse) throw new ExchangeError("Sparse indices are not supported.");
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
  #accessor(index: unknown, what: string): { view: DataView | undefined; offset: number; stride: number; count: number; type: string; componentType: number; sparse: boolean } {
    const accessors = list(this.json.accessors, "The accessor list");
    const accessor = record(accessors[integer(index, `The accessor of ${what.toLowerCase()}`, accessors.length - 1)], "An accessor");
    const sparse = accessor.sparse !== undefined;
    const count = integer(accessor.count, "An accessor's count", 1e9);
    const componentType = integer(accessor.componentType, "An accessor's component type", 1e6);
    const bytes = COMPONENT_BYTES[componentType];
    const size = typeof accessor.type === "string" ? TYPE_SIZES[accessor.type] : undefined;
    if (!bytes || !size) throw new ExchangeError("An accessor has an unknown type.");
    const element = bytes * size;
    if (accessor.bufferView === undefined) {
      // Elements without data cost the file nothing, so all of a file's together may be only as many as a mesh's vertices.
      this.#unbacked += count;
      if (this.#unbacked > MAX_MESH_VERTICES) throw new ExchangeError("The file's accessors declare more elements without data than a model can hold.");
      return { view: undefined, offset: 0, stride: element, count, type: accessor.type as string, componentType, sparse };
    }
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
    return { view: new DataView(buffer.buffer, buffer.byteOffset + start, length), offset, stride, count, type: accessor.type as string, componentType, sparse };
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
    const metallic = clamp(number(pbr.metallicFactor ?? 1, "A metallic factor"));
    const roughness = clamp(number(pbr.roughnessFactor ?? 1, "A roughness factor"));
    const emissive = numbers(material.emissiveFactor ?? [0, 0, 0], 3, "An emissive colour");
    const extensions = record(material.extensions ?? {}, "A material's extensions");
    const extension = (key: string) => (extensions[key] === undefined ? undefined : record(extensions[key], `A material's ${key}`));
    const specular = number(extension("KHR_materials_specular")?.specularFactor ?? 1, "A specular factor");
    const color = new Color().setRGB(clamp(base[0]!), clamp(base[1]!), clamp(base[2]!), LinearSRGBColorSpace);
    const brightest = Math.max(base[0]!, base[1]!, base[2]!, 1e-6);
    const name = typeof material.name === "string" ? material.name : "";
    const diffuse = `#${color.getHexString()}`;
    // Studio exports give objects without a material one named after their wire colour; that colour comes back as the wire colour.
    const wire = /^Color (#[0-9a-f]{6})$/i.exec(name)?.[1]?.toLowerCase();
    const params: Record<string, ParamValue> = {
      diffuse, metalness: metallic * 100, glossiness: (1 - roughness) * 100,
      specular_level: clamp(specular) * 100, opacity: material.alphaMode === "BLEND" ? clamp(base[3]!) * 100 : 100,
      // Studio materials glow in their own colour, by a share of it.
      self_illumination: clamp(Math.max(...emissive) / brightest) * 100,
    };
    const coat = extension("KHR_materials_clearcoat"), sheen = extension("KHR_materials_sheen"), volume = extension("KHR_materials_volume");
    if (coat) {
      params.coat = clamp(number(coat.clearcoatFactor ?? 0, "A clear coat")) * 100;
      params.coat_glossiness = (1 - clamp(number(coat.clearcoatRoughnessFactor ?? 0, "A clear coat's roughness"))) * 100;
    }
    const tint = sheen ? numbers(sheen.sheenColorFactor ?? [0, 0, 0], 3, "A sheen colour") : [0, 0, 0];
    if (sheen && Math.max(...tint) > 0) {
      Object.assign(params, { sheen: 100, sheen_color: linearHex(tint), sheen_glossiness: (1 - clamp(number(sheen.sheenRoughnessFactor ?? 0, "A sheen's roughness"))) * 100 });
    }
    const transmission = extension("KHR_materials_transmission");
    if (transmission) params.refraction = clamp(number(transmission.transmissionFactor ?? 0, "A transmission")) * 100;
    const ior = extension("KHR_materials_ior");
    if (ior) params.ior = number(ior.ior ?? 1.5, "An index of refraction");
    // Light inside turns to the attenuation colour after its distance, as an Absorption Depth has it.
    const distance = volume?.attenuationDistance === undefined ? Infinity : number(volume.attenuationDistance, "An attenuation distance");
    if (volume && distance > 0 && Number.isFinite(distance)) {
      Object.assign(params, { absorption_color: linearHex(numbers(volume.attenuationColor ?? [1, 1, 1], 3, "An attenuation colour")), absorption_depth: distance });
    }
    const maps = this.#maps(material, pbr, params, { metallic, roughness, emissive: clamp(Math.max(...emissive)) });
    return { name, ...(wire === diffuse ? { wireColor: Number.parseInt(wire.slice(1), 16) } : {}), params, ...(Object.keys(maps).length ? { maps } : {}) };
  }

  /**
   * A material's textures as bitmap maps, each factor folded into its amount: the base colour; roughness and metalness
   * from one picture's green and blue (Glossiness reads green inverted and blends down from full, so its roughness is
   * the factor times green); normals at their scale; the glow at the brightest emissive factor; and where the alpha is
   * a mask, the base colour's alpha cutting the surface away, as near the cutoff as an Opacity map's half allows.
   */
  #maps(material: Json, pbr: Json, params: Record<string, ParamValue>, factors: { metallic: number; roughness: number; emissive: number }): Partial<Record<MapSlot, MaterialMap>> {
    const maps: Partial<Record<MapSlot, MaterialMap>> = {};
    const bitmap = (info: unknown, extra: ParamValues = {}): MaterialMap | undefined => {
      const texture = this.#texture(info);
      const map = newMap("bitmap");
      return texture && { ...map, params: { ...map.params, u_tile: texture.tile[0], v_tile: texture.tile[1], ...extra }, image: texture.image };
    };
    const color = bitmap(pbr.baseColorTexture);
    if (color) maps.diffuse = color;
    if (color && material.alphaMode === "MASK") {
      const cutoff = material.alphaCutoff === undefined ? 0.5 : clamp(number(material.alphaCutoff, "An alpha cutoff"));
      if (cutoff > 0.5) this.#notes.add("Alpha cutoffs above one half cut at one half.");
      maps.opacity = { ...color, params: { ...color.params, mono: "alpha" } };
      params.opacity_amount = Math.min(100, 50 / Math.max(0.5, 1 - cutoff));
    }
    const gloss = bitmap(pbr.metallicRoughnessTexture, { mono: "green", invert: true });
    if (gloss) {
      maps.glossiness = gloss;
      maps.metalness = { ...gloss, params: { ...gloss.params, mono: "blue", invert: false } };
      Object.assign(params, { glossiness: 100, glossiness_amount: factors.roughness * 100, metalness: 0, metalness_amount: factors.metallic * 100 });
    }
    const normal = bitmap(material.normalTexture);
    if (normal) {
      maps.normal = normal;
      params.normal_amount = clamp(number(record(material.normalTexture, "A normal texture").scale ?? 1, "A normal scale")) * 100;
    }
    const glow = bitmap(material.emissiveTexture);
    if (glow) {
      maps.self_illumination = glow;
      Object.assign(params, { self_illumination: 0, self_illumination_amount: factors.emissive * 100 });
    }
    if (material.occlusionTexture !== undefined) this.#notes.add("Ambient occlusion textures were left out.");
    return maps;
  }

  /** A texture reference's picture and its tiling; undefined, with a note, where this release cannot take it. */
  #texture(info: unknown): { image: MapImage; tile: [number, number] } | undefined {
    if (info === undefined) return undefined;
    const reference = record(info, "A texture reference");
    const textures = list(this.json.textures, "The texture list");
    const texture = record(textures[integer(reference.index, "A texture index", textures.length - 1)], "A texture");
    const transform = record(record(reference.extensions ?? {}, "A texture reference's extensions").KHR_texture_transform ?? {}, "A texture transform");
    if ((transform.texCoord ?? reference.texCoord ?? 0) !== 0) { this.#notes.add("Textures on a second set of texture coordinates were left out."); return undefined; }
    // WebP pictures may stand in an extension; compressed GPU textures cannot be read.
    const source = texture.source ?? record(record(texture.extensions ?? {}, "A texture's extensions").EXT_texture_webp ?? {}, "A WebP texture").source;
    if (source === undefined) { this.#notes.add("Textures in compressed forms were left out."); return undefined; }
    const image = this.#image(integer(source, "A texture's picture", list(this.json.images, "The image list").length - 1));
    if (!image) return undefined;
    const offset = transform.offset === undefined ? [0, 0] : numbers(transform.offset, 2, "A texture's offset");
    const scale = transform.scale === undefined ? [1, 1] : numbers(transform.scale, 2, "A texture's scale");
    const turn = transform.rotation === undefined ? 0 : number(transform.rotation, "A texture's turn");
    // A Studio map's tiles start at the bottom of its picture and glTF's at the top: they show the same rows where
    // u's offset is whole pictures and v's whole pictures less its tiling (as the Studio's exports write it).
    const whole = (value: number) => Math.abs(value - Math.round(value)) < 1e-6;
    if (turn !== 0 || scale.some((value) => value <= 0) || !whole(offset[0]!) || !whole(offset[1]! + scale[1]!)) {
      this.#notes.add("Texture offsets, turns and mirroring were left out, and tiling by part of a picture in v may show it shifted.");
    }
    const tile = (value: number) => Math.min(10000, Math.max(0.001, Math.abs(value)));
    return { image, tile: [tile(scale[0]!), tile(scale[1]!)] };
  }

  /** A picture the file carries, read once however many textures show it; undefined, with a note, where it cannot be read. */
  #image(index: number): MapImage | undefined {
    if (this.#images.has(index)) return this.#images.get(index);
    const image = record(list(this.json.images, "The image list")[index], "An image");
    let bytes: Uint8Array | undefined;
    if (image.bufferView !== undefined) bytes = this.#view(image.bufferView, "A picture");
    else if (typeof image.uri === "string" && image.uri.startsWith("data:")) {
      try {
        bytes = dataUri(image.uri);
      } catch {
        this.#notes.add("Textures whose embedded pictures could not be read were left out.");
      }
    } else this.#notes.add("Textures kept in separate files were left out: export the file as .glb, or with its pictures embedded.");
    const mediaType = bytes && imageType(bytes);
    if (bytes && (!mediaType || bytes.length > MAX_IMAGE_BYTES)) this.#notes.add("Textures in picture formats this release cannot read, or too large, were left out.");
    const named = typeof image.name === "string" && image.name.trim() ? image.name : `Texture ${index + 1}`;
    const found = bytes && mediaType && bytes.length <= MAX_IMAGE_BYTES ? { name: imageName(named), mediaType, sha256: hexDigest(sha256Portable(bytes)), bytes } : undefined;
    this.#images.set(index, found);
    return found;
  }

  /** A buffer view's bytes, copied out of their buffer. */
  #view(value: unknown, what: string): Uint8Array {
    const views = list(this.json.bufferViews, "The buffer view list");
    const view = record(views[integer(value, "A buffer view index", views.length - 1)], "A buffer view");
    const buffer = this.#buffer(view.buffer);
    const start = view.byteOffset === undefined ? 0 : integer(view.byteOffset, "A buffer view's offset", 2 ** 53);
    const size = integer(view.byteLength, "A buffer view's length", 2 ** 53);
    if (start + size > buffer.length) throw new ExchangeError(`${what} reaches past the end of its data.`);
    return buffer.slice(start, start + size);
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
