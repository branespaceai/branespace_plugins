/**
 * Scene nodes as the SCNE chunk stores them: every field read strictly, as scene files come from anywhere (unknown
 * fields and node kinds are kept for a newer release), and written back the same way. An editable mesh's arrays
 * live in a MESH chunk, which the node names by a key.
 */
import { MAX_MATERIAL_ID, type PolyMesh } from "../geometry/mesh/polymesh";
import { MORPH_CHANNELS, type MorphChannel } from "../geometry/modifiers/morph";
import { LATTICE_MOVE_LIMIT } from "../geometry/modifiers/ffd";
import { FFD_SIDES, isModifierKind, MODIFIERS } from "../geometry/modifiers/registry";
import { readParams, ParamError, type ParamSpec } from "../geometry/objects/params";
import { isPrimitiveKind, PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { BOOLEAN_PARAMS } from "../geometry/mesh/csg";
import { uvsChecksum, uvsFromText, uvsToText } from "../geometry/uv/unwrap";
import { imageName } from "../textures/images";
import type { LightProfile } from "../textures/ies";
import { MapError, mapFromJson, mapToJson } from "../textures/maps";
import { isParticleKind, particleParams, type ParticleKind } from "../geometry/particles/systems";
import { isWarpKind, WARP_TYPES, type WarpKind } from "../geometry/particles/warps";
import { LOFT_PARAMS, type Curve, type Deformations } from "../geometry/shapes/loft";
import { isShapeKind, SHAPE_PARAMS, SHAPES } from "../geometry/shapes/parametric";
import { KNOT_TYPES, makeKnot, type Knot, type KnotType, type Shape, type Spline } from "../geometry/shapes/spline";
import {
  AnimationError, animationFromJson, animationToJson, modifierSpecs, MOTION_KINDS, MOTION_PARAMS, MOTION_SLOTS, type Controller, type Motion,
  type MotionSlot, type NodeAnimation, type TransformChannel,
} from "./animation";
import {
  BONE_KIND, BONE_PARAMS, CAMERA_KIND, CAMERA_PARAMS, DUMMY_KIND, DUMMY_PARAMS, GROUP_KIND, LIGHT_FILE_KINDS, LIGHT_KINDS, LIGHT_PARAMS, TARGET_KIND,
} from "./lights";
import {
  BOOLEAN_KIND, COORDINATE_LIMIT, IDENTITY, isGeometry, LOFT_KIND, MAX_BINDINGS, MAX_BOOLEAN_DEPTH, MAX_LOFT_SECTIONS, MAX_MODIFIERS, MAX_SPLINE_KNOTS,
  MESH_KIND, SCALE_RANGE, SPLINE_KIND, validName, type ForeignNode, type GeometryNode, type IkSettings, type Instance, type JointAxis, type LoftPath,
  type LoftShape, type ObjectNode, type SceneNode, type Skin, type SkinWeights, type StackEntry, type Transform, type Vec3,
} from "./nodes";

export class NodeError extends Error {}

const ID = /^[A-Za-z0-9_-]{1,40}$/;
const COLOR = /^#[0-9a-f]{6}$/i;
const KNOWN = new Set(["id", "name", "kind", "params", "transform", "color", "hidden", "frozen", "modifiers", "material", "parent", "offset", "animation", "motion", "instance", "ik", "skin",
  "warps"]);
const MESH_KNOWN = new Set(["id", "name", "kind", "mesh", "transform", "color", "hidden", "frozen", "modifiers", "material", "parent", "offset", "animation", "motion", "instance", "ik",
  "skin", "warps", "face_ids"]);
const SPLINE_KNOWN = new Set([...KNOWN, "splines"]);
const LOFT_KNOWN = new Set([...KNOWN, "path", "sections", "deformations"]);
const BOOLEAN_KNOWN = new Set([...KNOWN, "operands"]);
const MAX_SPLINES = 100000;
const PLAIN_KNOWN = new Set(["id", "name", "kind", "params", "transform", "hidden", "frozen", "parent", "animation", "motion", "instance", "ik"]);
/** Omni and spot lights may also carry a light profile. */
const PROFILED_KNOWN = new Set([...PLAIN_KNOWN, "profile"]);
const GROUP_KNOWN = new Set(["id", "name", "kind", "open", "transform", "hidden", "frozen", "parent", "animation", "motion", "ik"]);
const TARGET_KNOWN = new Set(["id", "name", "kind", "transform", "hidden", "frozen", "parent", "animation", "motion", "ik"]);
const CONTROLLER_KNOWN = new Set(["kind", "node", "params"]);
const LIGHT_BY_FILE_KIND = new Map(LIGHT_KINDS.map((kind) => [LIGHT_FILE_KINDS[kind], kind]));
const MODIFIER_KNOWN = new Set(["id", "kind", "enabled", "params", "uvs", "uvs_topology", "uvs_checksum", "pins", "channels", "lattice", "map"]);

/** Read a node; `meshes` holds the file's MESH records by key, for editable meshes. */
export function nodeFromJson(value: unknown, meshes: ReadonlyMap<string, PolyMesh> = new Map(), depth = 0): SceneNode {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError("A scene node is malformed.");
  const item = value as Record<string, unknown>;
  const id = typeof item.id === "string" && ID.test(item.id) ? item.id : undefined;
  const name = typeof item.name === "string" ? item.name : "";
  if (!id) throw new NodeError("A scene node has no valid id.");
  const isMesh = item.kind === MESH_KIND, isSpline = item.kind === SPLINE_KIND, isLoft = item.kind === LOFT_KIND, isBoolean = item.kind === BOOLEAN_KIND;
  const light = LIGHT_BY_FILE_KIND.get(String(item.kind));
  const isCamera = item.kind === CAMERA_KIND, isDummy = item.kind === DUMMY_KIND, isGroup = item.kind === GROUP_KIND, isTarget = item.kind === TARGET_KIND;
  const isBone = item.kind === BONE_KIND;
  const warp = isWarpKind(String(item.kind)) ? item.kind as WarpKind : undefined, particles = isParticleKind(String(item.kind)) ? item.kind as ParticleKind : undefined;
  if (!isMesh && !isSpline && !isLoft && !isBoolean && !light && !isCamera && !isDummy && !isBone && !warp && !particles && !isGroup && !isTarget && !isPrimitiveKind(item.kind)
    && !isShapeKind(item.kind)) {
    return { type: "foreign", id, name: name || id, kind: String(item.kind ?? "unknown"), raw: item };
  }
  if (!validName(name)) throw new NodeError(`Node ${id} has an invalid name.`);
  for (const flag of ["hidden", "frozen"]) {
    if (item[flag] !== undefined && typeof item[flag] !== "boolean") throw new NodeError(`Node ${name} has an invalid ${flag} flag.`);
  }
  if (item.parent !== undefined && (typeof item.parent !== "string" || !ID.test(item.parent) || item.parent === id)) throw new NodeError(`Node ${name} names an invalid parent.`);
  const placed = {
    id, name, transform: transformFromJson(item.transform, name), hidden: item.hidden === true, frozen: item.frozen === true,
    ...(typeof item.parent === "string" ? { parent: item.parent } : {}), ...motionFromJson(item.motion, id, name), ...ikFromJson(item.ik, id, name),
  };
  if (isGroup) {
    if (item.open !== undefined && typeof item.open !== "boolean") throw new NodeError(`Group ${name} has an invalid open flag.`);
    const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !GROUP_KNOWN.has(key)));
    return { type: "group", ...placed, ...readAnimation(item.animation, name, [], [], placed.motion), open: item.open === true, extra };
  }
  if (isTarget) {
    const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !TARGET_KNOWN.has(key)));
    return { type: "target", ...placed, ...readAnimation(item.animation, name, [], [], placed.motion), extra };
  }
  if (light || isCamera || isDummy || isBone || warp) {
    const specs = light ? LIGHT_PARAMS[light] : isCamera ? CAMERA_PARAMS : isBone ? BONE_PARAMS : warp ? WARP_TYPES[warp].params : DUMMY_PARAMS;
    const read = readStoredParams(specs, item.params, name);
    const profiled = light === "omni" || light === "spot";
    const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !(profiled ? PROFILED_KNOWN : PLAIN_KNOWN).has(key)));
    const keyed = { ...placed, ...readAnimation(item.animation, name, specs, [], placed.motion), ...instanceFromJson(item.instance, name), params: read.params, extraParams: read.extra, extra };
    return light ? { type: "light", ...keyed, kind: light, ...(profiled && item.profile !== undefined ? { profile: profileFromJson(item.profile, name) } : {}) } : isCamera ? { type: "camera", ...keyed } : isBone ? { type: "bone", ...keyed }
      : warp ? { type: "warp", ...keyed, kind: warp } : { type: "dummy", ...keyed };
  }
  if (typeof item.color !== "string" || !COLOR.test(item.color)) throw new NodeError(`Node ${name} has an invalid colour.`);
  if (item.material !== undefined && (typeof item.material !== "string" || !ID.test(item.material))) throw new NodeError(`Node ${name} names an invalid material.`);
  const modifiers = modifiersFromJson(item.modifiers, name);
  const common = {
    ...placed, color: Number.parseInt(item.color.slice(1), 16), modifiers, ...instanceFromJson(item.instance, name), ...skinFromJson(item.skin, id, name),
    ...warpsFromJson(item.warps, id, name),
    ...(typeof item.material === "string" ? { material: item.material } : {}),
    ...(item.offset === undefined ? {} : { offset: transformFromJson(item.offset, name, "pivot offset") }),
  };
  if (isMesh) {
    const stored = typeof item.mesh === "string" ? meshes.get(item.mesh) : undefined;
    if (!stored) throw new NodeError(`The mesh data of ${name} is missing from the file.`);
    const mesh = faceIdsFromJson(item.face_ids, stored, name);
    return { type: "mesh", ...common, ...readAnimation(item.animation, name, [], modifiers, placed.motion), mesh, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !MESH_KNOWN.has(key))) };
  }
  if (isSpline) {
    const read = readStoredParams(SHAPE_PARAMS, item.params, name);
    return {
      type: "spline", ...common, ...readAnimation(item.animation, name, SHAPE_PARAMS, modifiers, placed.motion), shape: splinesFromJson(item.splines, name), params: read.params,
      extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !SPLINE_KNOWN.has(key))),
    };
  }
  if (isLoft) {
    const read = readStoredParams(LOFT_PARAMS, item.params, name);
    return {
      type: "loft", ...common, ...readAnimation(item.animation, name, LOFT_PARAMS, modifiers, placed.motion), params: read.params, extraParams: read.extra,
      path: loftPathFromJson(item.path, name), sections: loftShapesFromJson(item.sections, name), deformations: deformationsFromJson(item.deformations, name),
      extra: Object.fromEntries(Object.entries(item).filter(([key]) => !LOFT_KNOWN.has(key))),
    };
  }
  if (isBoolean) {
    const read = readStoredParams(BOOLEAN_PARAMS, item.params, name);
    if (!Array.isArray(item.operands) || item.operands.length !== 2 || depth >= MAX_BOOLEAN_DEPTH) throw new NodeError(`The operands of ${name} are malformed.`);
    const operands = item.operands.map((raw) => nodeFromJson(raw, meshes, depth + 1));
    if (!operands.every(isGeometry)) throw new NodeError(`An operand of ${name} is not an object with geometry.`);
    return {
      type: "boolean", ...common, ...readAnimation(item.animation, name, BOOLEAN_PARAMS, modifiers, placed.motion), params: read.params, extraParams: read.extra,
      operands: operands as unknown as readonly [GeometryNode, GeometryNode], extra: Object.fromEntries(Object.entries(item).filter(([key]) => !BOOLEAN_KNOWN.has(key))),
    };
  }
  if (particles) {
    const specs = particleParams(particles);
    const read = readStoredParams(specs, item.params, name);
    return {
      type: "particles", ...common, ...readAnimation(item.animation, name, specs, modifiers, placed.motion), kind: particles, params: read.params,
      extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))),
    };
  }
  if (isShapeKind(item.kind)) {
    const kind = item.kind;
    const read = readStoredParams(SHAPES[kind].params, item.params, name);
    return {
      type: "shape", ...common, ...readAnimation(item.animation, name, SHAPES[kind].params, modifiers, placed.motion), kind, params: read.params,
      extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))),
    };
  }
  const kind = item.kind as PrimitiveKind;
  const read = readStoredParams(PRIMITIVES[kind].params, item.params, name);
  return {
    type: "primitive", ...common, ...readAnimation(item.animation, name, PRIMITIVES[kind].params, modifiers, placed.motion), kind, params: read.params,
    extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))),
  };
}

const VECTOR_CHECKS: Readonly<Record<TransformChannel, (value: number) => boolean>> = {
  position: (value) => Math.abs(value) <= COORDINATE_LIMIT,
  rotation: (value) => Math.abs(value) <= 1e6,
  scale: (value) => Math.abs(value) >= SCALE_RANGE.min && Math.abs(value) <= SCALE_RANGE.max,
};

/** An object's keys, checked as strictly as its stored values; none gives no field at all. */
function readAnimation(value: unknown, name: string, params: readonly ParamSpec[], modifiers: readonly StackEntry[], motion: Motion | undefined): { animation?: NodeAnimation } {
  try {
    const animation = animationFromJson(value, name, {
      vector: (channel, vector) => vector.every(VECTOR_CHECKS[channel]), params,
      modifier: (id) => modifierSpecs(modifiers.find((entry) => entry.id === id)),
      motion: new Set(MOTION_SLOTS.filter((slot) => motion?.[slot])),
    });
    return animation ? { animation } : {};
  } catch (error) {
    throw new NodeError(error instanceof AnimationError ? error.message : `The animation of ${name} is malformed.`);
  }
}

/** Bytes as base64, and back (undefined for what is not base64). */
const toBase64 = (bytes: Uint8Array) => { let text = ""; for (let at = 0; at < bytes.length; at += 0x8000) text += String.fromCharCode(...bytes.subarray(at, at + 0x8000)); return btoa(text); };
const fromBase64 = (value: unknown) => (typeof value === "string" && /^[A-Za-z0-9+/]*={0,2}$/.test(value) ? Uint8Array.from(atob(value), (character) => character.charCodeAt(0)) : undefined);

/** A Morph's channels from a file: each a slot, a name and its moves (base64 of little-endian 32-bit floats, three a vertex). */
function channelsFromJson(value: unknown): MorphChannel[] | undefined {
  if (!Array.isArray(value) || value.length > MORPH_CHANNELS) return undefined;
  const out: MorphChannel[] = [];
  for (const raw of value) {
    const item = raw !== null && typeof raw === "object" && !Array.isArray(raw) ? raw as Record<string, unknown> : {};
    const { slot, name } = item;
    if (!Number.isInteger(slot) || (slot as number) < 1 || (slot as number) > MORPH_CHANNELS || out.some((channel) => channel.slot === slot)) return undefined;
    if (typeof name !== "string" || name.length > 200 || [...name].some((character) => character.charCodeAt(0) < 32 || character.charCodeAt(0) === 127)) return undefined;
    let bytes: Uint8Array | undefined;
    try { bytes = fromBase64(item.deltas); } catch { return undefined; }
    if (!bytes || bytes.length % 12 !== 0) return undefined;
    const view = new DataView(bytes.buffer);
    const deltas = Float32Array.from({ length: bytes.length / 4 }, (_, at) => view.getFloat32(at * 4, true));
    if (!deltas.every((delta) => Number.isFinite(delta) && Math.abs(delta) <= COORDINATE_LIMIT)) return undefined;
    out.push({ slot: slot as number, name, deltas });
  }
  return out.sort((a, b) => a.slot - b.slot);
}

/** An FFD's control points' moves from a file: base64 of little-endian 32-bit floats, three for each of its sides cubed control points. */
function latticeFromJson(value: unknown, sides: number | undefined): Float32Array | undefined {
  let bytes: Uint8Array | undefined;
  try { bytes = fromBase64(value); } catch { return undefined; }
  if (!sides || !bytes || bytes.length !== 12 * sides ** 3) return undefined;
  const view = new DataView(bytes.buffer);
  const moves = Float32Array.from({ length: bytes.length / 4 }, (_, at) => view.getFloat32(at * 4, true));
  return moves.every((move) => Number.isFinite(move) && Math.abs(move) <= LATTICE_MOVE_LIMIT) ? moves : undefined;
}

/** A file's skin weights: {"bones": base64 of 16-bit numbers, "amounts": base64 of 32-bit floats}, four a vertex, little-endian. */
function skinWeightsFromJson(value: unknown, bones: number): SkinWeights | undefined {
  const item = value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
  const which = fromBase64(item?.bones), shares = fromBase64(item?.amounts);
  if (!which || !shares || which.length % 8 !== 0 || shares.length !== which.length * 2) return undefined;
  const at = new DataView(which.buffer), of = new DataView(shares.buffer);
  const out = { bones: Uint16Array.from({ length: which.length / 2 }, (_, slot) => at.getUint16(slot * 2, true)), amounts: Float32Array.from({ length: shares.length / 4 }, (_, slot) => of.getFloat32(slot * 4, true)) };
  if (!out.bones.every((bone) => bone < bones) || !out.amounts.every((amount) => Number.isFinite(amount) && amount >= 0 && amount <= 1.0001)) return undefined;
  // Each vertex's shares add up to 1 (or are all nothing, for the envelopes to weigh it).
  for (let slot = 0; slot < out.amounts.length; slot += 4) {
    const sum = out.amounts[slot]! + out.amounts[slot + 1]! + out.amounts[slot + 2]! + out.amounts[slot + 3]!;
    if (sum > 0) for (let part = slot; part < slot + 4; part += 1) out.amounts[part]! /= sum;
  }
  return out;
}

function skinWeightsToJson(weights: SkinWeights): Record<string, string> {
  const which = new Uint8Array(weights.bones.length * 2), shares = new Uint8Array(weights.amounts.length * 4);
  const at = new DataView(which.buffer), of = new DataView(shares.buffer);
  weights.bones.forEach((bone, slot) => at.setUint16(slot * 2, bone, true));
  weights.amounts.forEach((amount, slot) => of.setFloat32(slot * 4, amount, true));
  return { bones: toBase64(which), amounts: toBase64(shares) };
}

/** A skin: {"bind": [16 numbers], "inner": n, "outer": n, "bones": [{"node": id, "bind": [16 numbers]}, ...], "weights"?: {...}}. */
function skinFromJson(value: unknown, id: string, name: string): { skin?: Skin } {
  if (value === undefined) return {};
  const item = value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
  const matrix = (raw: unknown) => Array.isArray(raw) && raw.length === 16 && raw.every((v) => typeof v === "number" && Number.isFinite(v) && Math.abs(v) <= COORDINATE_LIMIT);
  const bones = item && Array.isArray(item.bones) && item.bones.length <= 256 ? item.bones : undefined;
  const valid = item && matrix(item.bind) && typeof item.inner === "number" && typeof item.outer === "number" && item.inner >= 0 && item.outer >= item.inner
    && item.outer <= COORDINATE_LIMIT && bones?.every((bone) => bone !== null && typeof bone === "object" && typeof bone.node === "string" && ID.test(bone.node)
      && bone.node !== id && matrix(bone.bind));
  if (!valid) throw new NodeError(`The skin of ${name} is malformed.`);
  // 0.0.29 to 0.0.42 saved a file's weights on a skin that had lost all its bones, every share of them 0 of bone 0:
  // they open, and weigh nothing.
  const weights = item.weights === undefined ? undefined : skinWeightsFromJson(item.weights, Math.max(1, bones!.length));
  if (item.weights !== undefined && !weights) throw new NodeError(`The skin weights of ${name} are malformed.`);
  return { skin: {
    bind: item.bind as number[], inner: item.inner as number, outer: item.outer as number,
    bones: (bones as { node: string; bind: number[] }[]).map((bone) => ({ node: bone.node, bind: bone.bind })), ...(weights && bones!.length > 0 ? { weights } : {}),
  } };
}

/**
 * An editable mesh's material IDs, kept in the node as runs of [id, faces] so MESH records stay as older
 * releases read them. Runs that no longer cover the mesh's faces (an older release edited it) are dropped.
 */
const identified = new WeakMap<PolyMesh, Map<string, PolyMesh>>();
function faceIdsFromJson(value: unknown, mesh: PolyMesh, name: string): PolyMesh {
  if (value === undefined) return mesh;
  const runs = Array.isArray(value) && value.every((run) => Array.isArray(run) && run.length === 2 && run.every((n) => Number.isInteger(n) && n >= 1)
    && run[0] <= MAX_MATERIAL_ID) ? value as [number, number][] : undefined;
  if (!runs) throw new NodeError(`The material IDs of ${name} are malformed.`);
  const faces = mesh.faceStarts.length - 1;
  if (runs.reduce((total, [, count]) => total + count, 0) !== faces) return mesh;
  // Nodes that shared a mesh with the same IDs share it again.
  const key = JSON.stringify(runs);
  const known = identified.get(mesh)?.get(key);
  if (known) return known;
  const ids = new Uint32Array(faces);
  let at = 0;
  for (const [id, count] of runs) { ids.fill(id, at, at + count); at += count; }
  const result = { ...mesh, materialIds: ids };
  identified.set(mesh, (identified.get(mesh) ?? new Map()).set(key, result));
  return result;
}

function faceIdsToJson(mesh: PolyMesh): { face_ids?: [number, number][] } {
  const ids = mesh.materialIds;
  if (!ids || ids.every((id) => id === 1)) return {};
  const runs: [number, number][] = [];
  for (const id of ids) {
    const last = runs[runs.length - 1];
    if (last && last[0] === id) last[1] += 1;
    else runs.push([id, 1]);
  }
  return { face_ids: runs };
}

/** Space warp bindings: the ids of at most 64 warps, each once, never the object itself. */
function warpsFromJson(value: unknown, id: string, name: string): { warps?: readonly string[] } {
  if (value === undefined) return {};
  const valid = Array.isArray(value) && value.length <= MAX_BINDINGS && new Set(value).size === value.length
    && value.every((item) => typeof item === "string" && ID.test(item) && item !== id);
  if (!valid) throw new NodeError(`The space warp bindings of ${name} are malformed.`);
  return { warps: value as string[] };
}

/** IK settings: {"terminator": bool, "joints": [x, y, z] each {"active", "limited", "from", "to"}, "follow": id}. */
function ikFromJson(value: unknown, id: string, name: string): { ik?: IkSettings } {
  if (value === undefined) return {};
  const record = (raw: unknown) => (raw !== null && typeof raw === "object" && !Array.isArray(raw) ? raw as Record<string, unknown> : undefined);
  const item = record(value);
  const angle = (raw: unknown) => typeof raw === "number" && Number.isFinite(raw) && Math.abs(raw) <= 36000;
  const joints = item && Array.isArray(item.joints) && item.joints.length === 3 ? item.joints.map(record) : undefined;
  const valid = item && typeof item.terminator === "boolean" && joints?.every((joint) => joint && typeof joint.active === "boolean" && typeof joint.limited === "boolean"
    && angle(joint.from) && angle(joint.to) && (joint.from as number) <= (joint.to as number))
    && (item.follow === undefined || (typeof item.follow === "string" && ID.test(item.follow) && item.follow !== id));
  if (!valid) throw new NodeError(`The IK settings of ${name} are malformed.`);
  const axis = (joint: Record<string, unknown>): JointAxis => ({ active: joint.active as boolean, limited: joint.limited as boolean, from: joint.from as number, to: joint.to as number });
  return { ik: { terminator: item.terminator as boolean, joints: [axis(joints![0]!), axis(joints![1]!), axis(joints![2]!)], ...(typeof item.follow === "string" ? { follow: item.follow } : {}) } };
}

const ikToJson = (ik: IkSettings) => ({
  terminator: ik.terminator, joints: ik.joints.map((joint) => ({ active: joint.active, limited: joint.limited, from: joint.from, to: joint.to })),
  ...(ik.follow ? { follow: ik.follow } : {}),
});

/** Which objects a node shares with: {"group": id}, with "reference": true for a reference. */
function instanceFromJson(value: unknown, name: string): { instance?: Instance } {
  if (value === undefined) return {};
  const item = value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
  if (!item || typeof item.group !== "string" || !ID.test(item.group) || (item.reference !== undefined && typeof item.reference !== "boolean")) {
    throw new NodeError(`${name} names its instances in a malformed way.`);
  }
  return { instance: { group: item.group, ...(item.reference ? { reference: true } : {}) } };
}

const instanceToJson = (node: ObjectNode) => (node.type !== "group" && node.type !== "target" && node.instance
  ? { instance: { group: node.instance.group, ...(node.instance.reference ? { reference: true } : {}) } } : {});

/**
 * A node's controllers: {"position": {"kind": "path", "node": id, "params": {...}}, "rotation": {"kind": "look_at", ...}}.
 * A slot or kind this release does not know refuses the file, since it would place the object elsewhere.
 */
function motionFromJson(value: unknown, id: string, name: string): { motion?: Motion } {
  if (value === undefined) return {};
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError(`The controllers of ${name} are malformed.`);
  const out: Partial<Record<MotionSlot, Controller>> = {};
  for (const [slot, raw] of Object.entries(value)) {
    const item = raw !== null && typeof raw === "object" && !Array.isArray(raw) ? raw as Record<string, unknown> : undefined;
    if (!(MOTION_SLOTS as readonly string[]).includes(slot) || item?.kind !== MOTION_KINDS[slot as MotionSlot]) throw new NodeError(`${name} has a controller this release does not know.`);
    if (typeof item.node !== "string" || !ID.test(item.node) || item.node === id) throw new NodeError(`A controller of ${name} names an invalid object.`);
    const read = readStoredParams(MOTION_PARAMS[slot as MotionSlot], item.params, `A controller of ${name}`);
    out[slot as MotionSlot] = { node: item.node, params: read.params, extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !CONTROLLER_KNOWN.has(key))) };
  }
  return Object.keys(out).length ? { motion: out } : {};
}

function motionToJson(motion: Motion): Record<string, unknown> {
  return Object.fromEntries(MOTION_SLOTS.flatMap((slot) => {
    const controller = motion[slot];
    return controller ? [[slot, { ...controller.extra, kind: MOTION_KINDS[slot], node: controller.node, params: { ...controller.extraParams, ...controller.params } }]] : [];
  }));
}

function readStoredParams(specs: readonly ParamSpec[], value: unknown, owner: string) {
  const params = value === undefined ? {} : value;
  if (params === null || typeof params !== "object" || Array.isArray(params)) throw new NodeError(`${owner} has malformed parameters.`);
  try {
    return readParams(specs, params as Record<string, unknown>);
  } catch (error) {
    throw new NodeError(`${owner}: ${error instanceof ParamError ? error.message : "invalid parameters."}`);
  }
}

function modifiersFromJson(value: unknown, name: string): StackEntry[] {
  if (value === undefined) return [];
  if (!Array.isArray(value) || value.length > MAX_MODIFIERS) throw new NodeError(`Node ${name} has a malformed modifier stack.`);
  const entries = value.map((raw): StackEntry => {
    if (raw === null || typeof raw !== "object" || Array.isArray(raw)) throw new NodeError(`Node ${name} has a malformed modifier.`);
    const item = raw as Record<string, unknown>;
    if (typeof item.id !== "string" || !ID.test(item.id)) throw new NodeError(`A modifier on ${name} has no valid id.`);
    if (!isModifierKind(item.kind)) return { type: "foreign", id: item.id, kind: String(item.kind ?? "unknown"), raw: item };
    if (item.enabled !== undefined && typeof item.enabled !== "boolean") throw new NodeError(`A modifier on ${name} has an invalid enabled flag.`);
    const read = readStoredParams(MODIFIERS[item.kind].params, item.params, `${MODIFIERS[item.kind].label} on ${name}`);
    const uvs = item.uvs === undefined ? undefined : uvsFromText(item.uvs);
    const topology = item.uvs_topology, checksum = item.uvs_checksum;
    const word = (value: unknown) => value === undefined || (Number.isInteger(value) && (value as number) >= 0 && (value as number) <= 0xffffffff);
    if ((item.uvs !== undefined && !uvs) || !word(topology) || !word(checksum)) throw new NodeError(`The mapping coordinates of a modifier on ${name} are malformed.`);
    // Coordinates that no longer match their checksum were edited by a release that kept the faces' fingerprint
    // as it was (0.0.21): the fingerprint is then not theirs, and only their corner count is checked.
    const fingerprint = topology !== undefined && (checksum === undefined || checksum === uvsChecksum(uvs!)) ? topology as number : undefined;
    // Pins name corners of the coordinates; ones that do not (left by a release that remapped them) are dropped.
    const pins = uvs && Array.isArray(item.pins) && item.pins.length > 0 && item.pins.every((corner) => Number.isInteger(corner) && corner >= 0 && corner < uvs.length / 2)
      ? [...new Set(item.pins as number[])].sort((a, b) => a - b) : undefined;
    // Channels are a Morph's and control points an FFD's; on other kinds they are a newer release's, kept as they came.
    const morph = item.kind === "morph", ffd = FFD_SIDES[item.kind] !== undefined;
    const channels = item.channels === undefined || !morph ? undefined : channelsFromJson(item.channels);
    if (item.channels !== undefined && morph && !channels) throw new NodeError(`The Morph channels of a modifier on ${name} are malformed.`);
    const lattice = item.lattice === undefined || !ffd ? undefined : latticeFromJson(item.lattice, FFD_SIDES[item.kind]);
    if (item.lattice !== undefined && ffd && !lattice) throw new NodeError(`The FFD control points of a modifier on ${name} are malformed.`);
    let map;
    try {
      map = item.map === undefined || item.kind !== "displace" ? undefined : mapFromJson(item.map, `The Displace map on ${name}`);
    } catch (error) {
      throw new NodeError(error instanceof MapError ? error.message : `The Displace map on ${name} is malformed.`);
    }
    return {
      ...(channels?.length ? { channels } : {}), ...(lattice ? { lattice } : {}), ...(map ? { map } : {}),
      ...(uvs ? { uvs, ...(fingerprint === undefined ? {} : { uvsTopology: fingerprint }), ...(pins ? { pins } : {}) } : {}),
      type: "modifier", id: item.id, kind: item.kind, enabled: item.enabled !== false, params: read.params, extraParams: read.extra,
      // A map, channels or control points on another kind of modifier are a newer release's, kept as they came.
      extra: Object.fromEntries(Object.entries(item).filter(([key]) => !MODIFIER_KNOWN.has(key) || (key === "map" && !map)
        || (key === "channels" && !morph) || (key === "lattice" && !ffd))),
    };
  });
  if (new Set(entries.map((entry) => entry.id)).size !== entries.length) throw new NodeError(`Two modifiers on ${name} share an id.`);
  return entries;
}

function modifierToJson(entry: StackEntry): Record<string, unknown> {
  if (entry.type === "foreign") return { ...entry.raw };
  return {
    ...entry.extra, id: entry.id, kind: entry.kind, enabled: entry.enabled, params: { ...entry.extraParams, ...entry.params },
    ...(entry.uvs ? {
      uvs: uvsToText(entry.uvs), ...(entry.uvsTopology === undefined ? {} : { uvs_topology: entry.uvsTopology, uvs_checksum: uvsChecksum(entry.uvs) }),
      ...(entry.pins?.length ? { pins: [...entry.pins] } : {}),
    } : {}),
    ...(entry.channels?.length ? { channels: entry.channels.map((channel) => ({
      slot: channel.slot, name: channel.name, deltas: uvsToText(channel.deltas),
    })) } : {}),
    ...(entry.lattice ? { lattice: uvsToText(entry.lattice) } : {}), ...(entry.map ? { map: mapToJson(entry.map) } : {}),
  };
}

/** Write a node; `meshKey` names an editable mesh's MESH record. */
export function nodeToJson(node: SceneNode, meshKey?: (mesh: PolyMesh) => string): Record<string, unknown> {
  if (node.type === "foreign") return { ...node.raw };
  const transform = transformToJson(node.transform);
  // Files without keys, controllers, modifiers, materials or links stay as they were before those existed.
  const keys = {
    ...(node.animation ? { animation: animationToJson(node.animation) } : {}), ...(node.motion ? { motion: motionToJson(node.motion) } : {}),
    ...(node.ik ? { ik: ikToJson(node.ik) } : {}),
  };
  const placed = { transform, hidden: node.hidden, frozen: node.frozen, ...(node.parent ? { parent: node.parent } : {}) };
  if (node.type === "group") return { ...node.extra, id: node.id, name: node.name, kind: GROUP_KIND, open: node.open, ...placed, ...keys };
  if (node.type === "target") return { ...node.extra, id: node.id, name: node.name, kind: TARGET_KIND, ...placed, ...keys };
  if (node.type === "light" || node.type === "camera" || node.type === "dummy" || node.type === "bone" || node.type === "warp") {
    const kind = node.type === "light" ? LIGHT_FILE_KINDS[node.kind] : node.type === "camera" ? CAMERA_KIND : node.type === "bone" ? BONE_KIND : node.type === "warp" ? node.kind
      : DUMMY_KIND;
    return {
      ...node.extra, id: node.id, name: node.name, kind, params: { ...node.extraParams, ...node.params }, ...placed, ...keys, ...instanceToJson(node),
      ...(node.type === "light" && node.profile ? { profile: { name: node.profile.name, sha256: node.profile.sha256 } } : {}),
    };
  }
  const common = {
    transform, color: `#${node.color.toString(16).padStart(6, "0")}`, hidden: node.hidden, frozen: node.frozen,
    ...(node.modifiers.length ? { modifiers: node.modifiers.map(modifierToJson) } : {}),
    ...(node.material ? { material: node.material } : {}),
    ...(node.parent ? { parent: node.parent } : {}),
    ...(node.offset ? { offset: transformToJson(node.offset) } : {}),
    ...keys, ...instanceToJson(node),
    ...(node.warps?.length ? { warps: [...node.warps] } : {}),
    ...(node.skin ? { skin: {
      bind: [...node.skin.bind], inner: node.skin.inner, outer: node.skin.outer, bones: node.skin.bones.map((bone) => ({ node: bone.node, bind: [...bone.bind] })),
      ...(node.skin.weights ? { weights: skinWeightsToJson(node.skin.weights) } : {}),
    } } : {}),
  };
  if (node.type === "mesh") {
    if (!meshKey) throw new NodeError(`The mesh of ${node.name} has nowhere to be written.`);
    return { ...node.extra, id: node.id, name: node.name, kind: MESH_KIND, mesh: meshKey(node.mesh), ...faceIdsToJson(node.mesh), ...common };
  }
  if (node.type === "spline") {
    return { ...node.extra, id: node.id, name: node.name, kind: SPLINE_KIND, splines: splinesToJson(node.shape), params: { ...node.extraParams, ...node.params }, ...common };
  }
  if (node.type === "boolean") {
    return {
      ...node.extra, id: node.id, name: node.name, kind: BOOLEAN_KIND, operands: node.operands.map((operand) => nodeToJson(operand, meshKey)),
      params: { ...node.extraParams, ...node.params }, ...common,
    };
  }
  if (node.type === "loft") {
    const source = (item: LoftPath) => ({ ...(item.node ? { node: item.node } : {}), splines: splinesToJson(item.shape) });
    return {
      ...node.extra, id: node.id, name: node.name, kind: LOFT_KIND, path: source(node.path), sections: node.sections.map((section) => ({ at: section.at, ...source(section) })),
      ...(node.deformations.scale || node.deformations.twist ? { deformations: Object.fromEntries((["scale", "twist"] as const).flatMap((kind) => {
        const curve = node.deformations[kind];
        return curve ? [[kind, { on: curve.on, points: curve.points.map(([x, y]) => [x, y]) }]] : [];
      })) } : {}),
      params: { ...node.extraParams, ...node.params }, ...common,
    };
  }
  return { ...node.extra, id: node.id, name: node.name, kind: node.kind, params: { ...node.extraParams, ...node.params }, ...common };
}

/**
 * An editable spline's splines: each closed or open, with two knots or more. A knot is its type and point, and
 * for Bezier types its handles as offsets from the point: ["corner", [x, y, z]] or ["bezier", point, in, out].
 */
function splinesFromJson(value: unknown, name: string): Shape {
  if (!Array.isArray(value) || value.length > MAX_SPLINES) throw new NodeError(`The splines of ${name} are malformed.`);
  let knots = 0;
  const vector = (raw: unknown): Vec3 => {
    if (!Array.isArray(raw) || raw.length !== 3 || !raw.every((v) => typeof v === "number" && Number.isFinite(v) && Math.abs(v) <= COORDINATE_LIMIT)) {
      throw new NodeError(`A knot of ${name} has an invalid point or handle.`);
    }
    return [raw[0], raw[1], raw[2]] as Vec3;
  };
  const knot = (raw: unknown): Knot => {
    const type = Array.isArray(raw) ? raw[0] : undefined;
    if (!(KNOT_TYPES as readonly unknown[]).includes(type)) throw new NodeError(`A knot of ${name} is malformed.`);
    const handles = type === "bezier" || type === "bezier_corner";
    const item = raw as unknown[];
    if (item.length !== (handles ? 4 : 2)) throw new NodeError(`A knot of ${name} is malformed.`);
    return handles ? makeKnot(type as KnotType, vector(item[1]), vector(item[2]), vector(item[3])) : makeKnot(type as KnotType, vector(item[1]));
  };
  return {
    splines: value.map((raw): Spline => {
      const item = raw !== null && typeof raw === "object" && !Array.isArray(raw) ? raw as Record<string, unknown> : undefined;
      if (!item || typeof item.closed !== "boolean" || !Array.isArray(item.knots) || item.knots.length < 2) throw new NodeError(`A spline of ${name} is malformed.`);
      knots += item.knots.length;
      if (knots > MAX_SPLINE_KNOTS) throw new NodeError(`${name} has more than ${MAX_SPLINE_KNOTS.toLocaleString("en-US")} knots.`);
      return { closed: item.closed, knots: item.knots.map(knot) };
    }),
  };
}

/** A loft's path: the shape it keeps, and the node it follows, which may be gone. */
function loftPathFromJson(value: unknown, name: string): LoftPath {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError(`The path of ${name} is malformed.`);
  const item = value as Record<string, unknown>;
  if (item.node !== undefined && (typeof item.node !== "string" || !ID.test(item.node))) throw new NodeError(`The path of ${name} names an invalid object.`);
  return { ...(typeof item.node === "string" ? { node: item.node } : {}), shape: splinesFromJson(item.splines, name) };
}

function loftShapesFromJson(value: unknown, name: string): LoftShape[] {
  if (!Array.isArray(value) || value.length > MAX_LOFT_SECTIONS) throw new NodeError(`The shapes of ${name} are malformed.`);
  return value.map((raw) => {
    const at = raw !== null && typeof raw === "object" ? (raw as Record<string, unknown>).at : undefined;
    if (typeof at !== "number" || !(at >= 0 && at <= 100)) throw new NodeError(`A shape of ${name} stands outside its path.`);
    return { at, ...loftPathFromJson(raw, name) };
  });
}

/** Scale and Twist curves: 2 to 1000 points of (per cent along the path, value), in order along the path. */
function deformationsFromJson(value: unknown, name: string): Deformations {
  if (value === undefined) return {};
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError(`The deformations of ${name} are malformed.`);
  const out: { scale?: { on: boolean; points: Curve }; twist?: { on: boolean; points: Curve } } = {};
  for (const kind of ["scale", "twist"] as const) {
    const raw = (value as Record<string, unknown>)[kind];
    if (raw === undefined) continue;
    const item = raw !== null && typeof raw === "object" && !Array.isArray(raw) ? raw as Record<string, unknown> : undefined;
    const points = item?.points;
    const valid = item && typeof item.on === "boolean" && Array.isArray(points) && points.length >= 2 && points.length <= 1000 && points.every((point, index) =>
      Array.isArray(point) && point.length === 2 && point.every((v) => typeof v === "number" && Number.isFinite(v)) && point[0] >= 0 && point[0] <= 100
        && Math.abs(point[1]) <= 1e6 && (index === 0 || point[0] >= (points[index - 1] as number[])[0]!));
    if (!valid) throw new NodeError(`The ${kind} deformation of ${name} is malformed.`);
    out[kind] = { on: item.on as boolean, points: (points as [number, number][]).map(([x, y]) => [x, y] as const) };
  }
  return out;
}

const splinesToJson = (shape: Shape) => shape.splines.map((spline) => ({
  closed: spline.closed,
  knots: spline.knots.map((knot) => (knot.type === "bezier" || knot.type === "bezier_corner" ? [knot.type, [...knot.point], [...knot.in], [...knot.out]] : [knot.type, [...knot.point]])),
}));

const transformToJson = (transform: Transform) => ({ position: [...transform.position], rotation: [...transform.rotation], scale: [...transform.scale] });

/** A foreign node's transform as far as it can be read, so what hangs from it stands where it should; else none. */
/** A light's profile as a file names it: its file name and the digest of the bytes an IMAG chunk carries, which the scene's reader adds. */
function profileFromJson(value: unknown, name: string): LightProfile {
  const item = value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};
  if (typeof item.name !== "string" || imageName(item.name) !== item.name || typeof item.sha256 !== "string" || !/^[0-9a-f]{64}$/.test(item.sha256)) {
    throw new NodeError(`The light profile of ${name} is named in a malformed way.`);
  }
  return { name: item.name, sha256: item.sha256 };
}

export function foreignTransform(node: ForeignNode): Transform {
  try {
    return transformFromJson(node.raw.transform, node.name);
  } catch {
    return IDENTITY;
  }
}

function transformFromJson(value: unknown, name: string, what = "transform"): Transform {
  if (value === undefined) return IDENTITY;
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError(`Node ${name} has a malformed ${what}.`);
  const item = value as Record<string, unknown>;
  const vector = (key: string, fallback: Vec3, check: (v: number) => boolean): Vec3 => {
    const raw = item[key];
    if (raw === undefined) return fallback;
    if (!Array.isArray(raw) || raw.length !== 3 || !raw.every((v) => typeof v === "number" && Number.isFinite(v) && check(v))) {
      throw new NodeError(`Node ${name} has an invalid ${what === "transform" ? key : `${what} ${key}`}.`);
    }
    return [raw[0], raw[1], raw[2]] as Vec3;
  };
  return {
    position: vector("position", IDENTITY.position, (v) => Math.abs(v) <= COORDINATE_LIMIT),
    rotation: vector("rotation", IDENTITY.rotation, (v) => Math.abs(v) <= 1e6),
    scale: vector("scale", IDENTITY.scale, (v) => Math.abs(v) >= SCALE_RANGE.min && Math.abs(v) <= SCALE_RANGE.max),
  };
}
