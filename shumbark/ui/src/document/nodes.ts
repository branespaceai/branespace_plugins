/**
 * Scene nodes, as stored in the SCNE chunk: parametric objects, shapes, editable meshes, editable splines and lofts
 * (with modifier stacks and an optional material), lights, cameras, their targets, dummies and group heads, each with
 * a transform. A node may hang from a parent, and its transform is then relative to the parent's; controllers may
 * place it by other objects instead (see hierarchy/links.ts). An editable mesh's arrays live in a MESH chunk; the
 * node names them by a key. An editable spline's knots, and a loft's path and section shapes, are written in the node.
 */
import { MAX_MATERIAL_ID, type PolyMesh } from "../geometry/mesh/polymesh";
import { isModifierKind, MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import { readParams, ParamError, type ParamSpec, type ParamValues } from "../geometry/objects/params";
import { isPrimitiveKind, PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { BOOLEAN_PARAMS } from "../geometry/mesh/csg";
import { uvsFromText, uvsToText } from "../geometry/mesh/unwrap";
import { isParticleKind, particleParams, type ParticleKind } from "../geometry/particles/systems";
import { isWarpKind, WARP_TYPES, type WarpKind } from "../geometry/particles/warps";
import { LOFT_PARAMS, type Curve, type Deformations } from "../geometry/shapes/loft";
import { isShapeKind, SHAPE_PARAMS, SHAPES, type ShapeKind } from "../geometry/shapes/parametric";
import { KNOT_TYPES, makeKnot, type Knot, type KnotType, type Shape, type Spline } from "../geometry/shapes/spline";
import {
  AnimationError, animationFromJson, animationToJson, modifierSpecs, MOTION_KINDS, MOTION_PARAMS, MOTION_SLOTS,
  type Controller, type Motion, type MotionSlot, type NodeAnimation, type TransformChannel,
} from "./animation";
import {
  BONE_KIND, BONE_PARAMS, CAMERA_KIND, CAMERA_PARAMS, DUMMY_KIND, DUMMY_PARAMS, GROUP_KIND, LIGHT_FILE_KINDS, LIGHT_KINDS, LIGHT_PARAMS, TARGET_KIND, type LightKind,
} from "./lights";

export type Vec3 = readonly [number, number, number];

/**
 * Instances and references share what they are made of with the other members of their group: all of them the
 * base object (its kind and parameters, or its mesh, splines or loft) with the parameters' keys, and those that
 * are no reference the modifier stack too, with its keys. Each keeps its own transform, name, colour and material.
 */
export interface Instance { readonly group: string; readonly reference?: boolean }

/** Position in scene units, rotation as XYZ Euler angles in degrees (as 3ds Max shows them), scale factors. */
export interface Transform { readonly position: Vec3; readonly rotation: Vec3; readonly scale: Vec3 }
export const IDENTITY: Transform = { position: [0, 0, 0], rotation: [0, 0, 0], scale: [1, 1, 1] };

export interface PrimitiveNode {
  readonly type: "primitive";
  readonly id: string;
  readonly name: string;
  readonly kind: PrimitiveKind;
  readonly params: ParamValues;
  readonly transform: Transform;
  /** Wire and object colour, 0xRRGGBB. */
  readonly color: number;
  readonly hidden: boolean;
  readonly frozen: boolean;
  /** Modifiers applied to the primitive, the first one first (the bottom of the stack). */
  readonly modifiers: readonly StackEntry[];
  /** The scene material it wears, by id; without one it renders in its wire colour. */
  readonly material?: string;
  /** The node it hangs from, by id; its transform is then relative to the parent's. */
  readonly parent?: string;
  /** Where the geometry sits relative to the pivot (the transform), once the pivot was moved apart from it. */
  readonly offset?: Transform;
  /** Its keys; the transform, parameters and modifiers above hold the values it has where it has none. */
  readonly animation?: NodeAnimation;
  /** Its controllers, which place it by other objects (a path, a target) instead of its own position or turn. */
  readonly motion?: Motion;
  /** How IK turns it as a joint of a chain, and where a chain ends (see hierarchy/ik.ts). */
  readonly ik?: IkSettings;
  /** The objects it shares its base object with (an instance its modifiers too), as Clone made them. */
  readonly instance?: Instance;
  readonly skin?: Skin;
  /** The space warps it is bound to, by id: forces and deflectors for particles, Ripple and Wave for surfaces. */
  readonly warps?: readonly string[];
  /** Parameters and fields from a newer release, written back unchanged. */
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

export interface Modifier {
  readonly type: "modifier";
  /** Unique within its node: m1, m2, ... */
  readonly id: string;
  readonly kind: ModifierKind;
  readonly enabled: boolean;
  readonly params: ParamValues;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
  /** An Unwrap UVW's own mapping coordinates, u and v per face corner of the mesh it receives; absent until edited. */
  readonly uvs?: Float32Array;
}

/** A modifier of a kind this release does not know: kept verbatim and skipped when the stack is evaluated. */
export interface ForeignModifier { readonly type: "foreign"; readonly id: string; readonly kind: string; readonly raw: Readonly<Record<string, unknown>> }
export type StackEntry = Modifier | ForeignModifier;
export const MAX_MODIFIERS = 64;

/** An editable mesh: geometry kept as polygons instead of parameters, from Collapse or Convert to Editable Mesh. */
export interface MeshNode {
  readonly type: "mesh";
  readonly id: string;
  readonly name: string;
  readonly mesh: PolyMesh;
  readonly transform: Transform;
  readonly color: number;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly modifiers: readonly StackEntry[];
  readonly material?: string;
  readonly parent?: string;
  readonly offset?: Transform;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly skin?: Skin;
  /** The space warps it is bound to, by id: forces and deflectors for particles, Ripple and Wave for surfaces. */
  readonly warps?: readonly string[];
  readonly extra: Readonly<Record<string, unknown>>;
}
export const MESH_KIND = "editable_mesh";

/** A parametric shape: splines built from its parameters, drawn as lines until a modifier such as Extrude makes surfaces of them. */
export interface ShapeNode {
  readonly type: "shape";
  readonly id: string;
  readonly name: string;
  readonly kind: ShapeKind;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly color: number;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly modifiers: readonly StackEntry[];
  readonly material?: string;
  readonly parent?: string;
  readonly offset?: Transform;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly skin?: Skin;
  /** The space warps it is bound to, by id: forces and deflectors for particles, Ripple and Wave for surfaces. */
  readonly warps?: readonly string[];
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** An editable spline: knots kept as they are, from Line, Convert to Editable Spline or an import, with a shape's Rendering and Interpolation. */
export interface SplineNode {
  readonly type: "spline";
  readonly id: string;
  readonly name: string;
  readonly shape: Shape;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly color: number;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly modifiers: readonly StackEntry[];
  readonly material?: string;
  readonly parent?: string;
  readonly offset?: Transform;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly skin?: Skin;
  /** The space warps it is bound to, by id: forces and deflectors for particles, Ripple and Wave for surfaces. */
  readonly warps?: readonly string[];
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}
export const SPLINE_KIND = "editable_spline";

/** A loft's path, or one of its sections: the shape it keeps, and the node it follows while that is there (Instance). */
export interface LoftPath { readonly node?: string; readonly shape: Shape }
export interface LoftShape extends LoftPath {
  /** Where along the path it stands, 0 to 100 per cent of the path's length. */
  readonly at: number;
}

/** A loft: section shapes swept along a path (see geometry/shapes/loft.ts), with its Skin Parameters and Deformations. */
export interface LoftNode {
  readonly type: "loft";
  readonly id: string;
  readonly name: string;
  readonly params: ParamValues;
  readonly path: LoftPath;
  readonly sections: readonly LoftShape[];
  readonly deformations: Deformations;
  readonly transform: Transform;
  readonly color: number;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly modifiers: readonly StackEntry[];
  readonly material?: string;
  readonly parent?: string;
  readonly offset?: Transform;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly skin?: Skin;
  /** The space warps it is bound to, by id: forces and deflectors for particles, Ripple and Wave for surfaces. */
  readonly warps?: readonly string[];
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}
export const LOFT_KIND = "loft";

/**
 * A boolean: two operands (geometry objects of their own, placed in the boolean's space) united, intersected or
 * one taken from the other, by its Operation parameter. It takes operand A's place in the scene, id and all.
 */
export interface BooleanNode {
  readonly type: "boolean";
  readonly id: string;
  readonly name: string;
  readonly params: ParamValues;
  readonly operands: readonly [GeometryNode, GeometryNode];
  readonly transform: Transform;
  readonly color: number;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly modifiers: readonly StackEntry[];
  readonly material?: string;
  readonly parent?: string;
  readonly offset?: Transform;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly skin?: Skin;
  /** The space warps it is bound to, by id: forces and deflectors for particles, Ripple and Wave for surfaces. */
  readonly warps?: readonly string[];
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}
export const BOOLEAN_KIND = "boolean";

/** A particle system: Spray or Snow, its particles worked out for the frame the scene stands at (see geometry/particles). */
export interface ParticlesNode {
  readonly type: "particles";
  readonly id: string;
  readonly name: string;
  readonly kind: ParticleKind;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly color: number;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly modifiers: readonly StackEntry[];
  readonly material?: string;
  readonly parent?: string;
  readonly offset?: Transform;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly skin?: Skin;
  readonly warps?: readonly string[];
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** A space warp: Gravity, Wind, Deflector, Ripple or Wave, acting on the objects bound to it; it never renders. */
export interface WarpNode {
  readonly type: "warp";
  readonly id: string;
  readonly name: string;
  readonly kind: WarpKind;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly parent?: string;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}
/** The most space warps one object is bound to. */
export const MAX_BINDINGS = 64;
/** Booleans nest (an operand may be a boolean) at most this deep. */
export const MAX_BOOLEAN_DEPTH = 16;
export const MAX_LOFT_SECTIONS = 1000;
/** The most knots an editable spline holds, all its splines together. */
export const MAX_SPLINE_KNOTS = 1_000_000;

/** A light; it shines along its local -Z axis (an omni light shines everywhere). */
export interface LightNode {
  readonly type: "light";
  readonly id: string;
  readonly name: string;
  readonly kind: LightKind;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly parent?: string;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** A camera; it looks along its local -Z axis, with its local Y up. */
export interface CameraNode {
  readonly type: "camera";
  readonly id: string;
  readonly name: string;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly parent?: string;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** A Dummy: a box that never renders, for other objects to hang from. */
export interface DummyNode {
  readonly type: "dummy";
  readonly id: string;
  readonly name: string;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly parent?: string;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/**
 * A bone: a joint of a chain, linked to the bone before it, drawn as a fin from its pivot to its first child bone
 * (or Length along its X when it has none, as the chain's last bone does).
 */
export interface BoneNode {
  readonly type: "bone";
  readonly id: string;
  readonly name: string;
  readonly params: ParamValues;
  readonly transform: Transform;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly parent?: string;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly instance?: Instance;
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/**
 * Skin: the bones a mesh bends with, each with where it stood when it was added (its bind matrix, pivot to world,
 * as 16 numbers in column order), where the mesh's geometry stood then, and how far the bones' envelopes reach.
 */
export interface Skin {
  readonly bones: readonly { readonly node: string; readonly bind: readonly number[] }[];
  readonly bind: readonly number[];
  readonly inner: number;
  readonly outer: number;
}

/** One axis of an object's rotational joint: whether IK may turn it, and with Limited only between From and To, in degrees. */
export interface JointAxis { readonly active: boolean; readonly limited: boolean; readonly from: number; readonly to: number }
/**
 * How IK treats an object: Terminator ends the chains that run up through it (it turns as their last joint), its
 * joint turns about the active axes of its own X, Y and Z, and as a chain's end it follows `follow` when IK is applied.
 */
export interface IkSettings { readonly terminator: boolean; readonly joints: readonly [JointAxis, JointAxis, JointAxis]; readonly follow?: string }
export const FREE_JOINT: JointAxis = { active: true, limited: false, from: 0, to: 0 };
export const DEFAULT_IK: IkSettings = { terminator: false, joints: [FREE_JOINT, FREE_JOINT, FREE_JOINT] };

/** A target: the point a target camera or light looks at, drawn as a small box. The two go together, made and deleted as one. */
export interface TargetNode {
  readonly type: "target";
  readonly id: string;
  readonly name: string;
  readonly transform: Transform;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly parent?: string;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** A group's head: its members hang from it. While the group is closed, a click on any member takes the whole group. */
export interface GroupNode {
  readonly type: "group";
  readonly id: string;
  readonly name: string;
  readonly open: boolean;
  readonly transform: Transform;
  readonly hidden: boolean;
  readonly frozen: boolean;
  readonly parent?: string;
  readonly animation?: NodeAnimation;
  readonly motion?: Motion;
  readonly ik?: IkSettings;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** A node of a kind this release does not know; it is shown in lists and saved back verbatim. */
export interface ForeignNode { readonly type: "foreign"; readonly id: string; readonly name: string; readonly kind: string; readonly raw: Readonly<Record<string, unknown>> }

/** Everything that has geometry: drawn as surfaces (or, for shapes, as lines), modified and given materials alike. */
export type GeometryNode = PrimitiveNode | MeshNode | ShapeNode | SplineNode | LoftNode | BooleanNode | ParticlesNode;
/** Everything this release knows: selected, transformed, linked, hidden, frozen, cloned and deleted alike. */
export type ObjectNode = GeometryNode | LightNode | CameraNode | DummyNode | BoneNode | WarpNode | TargetNode | GroupNode;
export type SceneNode = ObjectNode | ForeignNode;
export const isGeometry = (node: SceneNode): node is GeometryNode =>
  node.type === "primitive" || node.type === "mesh" || node.type === "shape" || node.type === "spline" || node.type === "loft" || node.type === "boolean"
  || node.type === "particles";
/** Parametric shapes and editable splines, whose stacks start from splines. */
export const isShapeNode = (node: SceneNode): node is ShapeNode | SplineNode => node.type === "shape" || node.type === "spline";
export const isObject = (node: SceneNode): node is ObjectNode => node.type !== "foreign";

export class NodeError extends Error {}

export const MAX_NODES = 100000;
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
const GROUP_KNOWN = new Set(["id", "name", "kind", "open", "transform", "hidden", "frozen", "parent", "animation", "motion", "ik"]);
const TARGET_KNOWN = new Set(["id", "name", "kind", "transform", "hidden", "frozen", "parent", "animation", "motion", "ik"]);
const CONTROLLER_KNOWN = new Set(["kind", "node", "params"]);
const LIGHT_BY_FILE_KIND = new Map(LIGHT_KINDS.map((kind) => [LIGHT_FILE_KINDS[kind], kind]));
const MODIFIER_KNOWN = new Set(["id", "kind", "enabled", "params", "uvs"]);
/** The largest coordinate a scene file accepts, in scene units. */
export const COORDINATE_LIMIT = 1e9;
export const SCALE_RANGE = { min: 1e-6, max: 1e6 } as const;

/** Clears float noise (9.999999999999993) and negative zero from computed values before they are stored. */
export function tidy(value: number): number {
  const rounded = Math.round(value * 1e9) / 1e9;
  return rounded === 0 ? 0 : rounded;
}

/** A computed coordinate as a scene file accepts it: in range and without float noise. */
export function fileCoordinate(value: number): number {
  return tidy(Math.min(COORDINATE_LIMIT, Math.max(-COORDINATE_LIMIT, value)));
}

/** A computed scale factor as a scene file accepts it: its size between 1e-6 and 1e6, its sign kept. */
export function fileScale(value: number): number {
  const size = Math.min(SCALE_RANGE.max, Math.max(SCALE_RANGE.min, Math.abs(value)));
  return value < 0 ? -size : size;
}

/** Random-looking but repeatable wire colours, in the spirit of Max's default object colours. */
export const WIRE_COLORS: readonly number[] = [
  0x8a2be2, 0x1a9a70, 0xe5a50a, 0x3c73c8, 0xc0392b, 0x2e9fbf, 0x86b31c, 0xd9579b, 0x7d5ab8, 0xe07b2b, 0x25a07e, 0xa6a6a6,
];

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
    const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !PLAIN_KNOWN.has(key)));
    const keyed = { ...placed, ...readAnimation(item.animation, name, specs, [], placed.motion), ...instanceFromJson(item.instance, name), params: read.params, extraParams: read.extra, extra };
    return light ? { type: "light", ...keyed, kind: light } : isCamera ? { type: "camera", ...keyed } : isBone ? { type: "bone", ...keyed }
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

/** A skin: {"bind": [16 numbers], "inner": n, "outer": n, "bones": [{"node": id, "bind": [16 numbers]}, ...]}. */
function skinFromJson(value: unknown, id: string, name: string): { skin?: Skin } {
  if (value === undefined) return {};
  const item = value !== null && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : undefined;
  const matrix = (raw: unknown) => Array.isArray(raw) && raw.length === 16 && raw.every((v) => typeof v === "number" && Number.isFinite(v) && Math.abs(v) <= COORDINATE_LIMIT);
  const bones = item && Array.isArray(item.bones) && item.bones.length <= 256 ? item.bones : undefined;
  const valid = item && matrix(item.bind) && typeof item.inner === "number" && typeof item.outer === "number" && item.inner >= 0 && item.outer >= item.inner
    && item.outer <= COORDINATE_LIMIT && bones?.every((bone) => bone !== null && typeof bone === "object" && typeof bone.node === "string" && ID.test(bone.node)
      && bone.node !== id && matrix(bone.bind));
  if (!valid) throw new NodeError(`The skin of ${name} is malformed.`);
  return { skin: { bind: item.bind as number[], inner: item.inner as number, outer: item.outer as number, bones: (bones as { node: string; bind: number[] }[]).map((bone) => ({ node: bone.node, bind: bone.bind })) } };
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
    if (item.uvs !== undefined && !uvs) throw new NodeError(`The mapping coordinates of a modifier on ${name} are malformed.`);
    return {
      ...(uvs ? { uvs } : {}),
      type: "modifier", id: item.id, kind: item.kind, enabled: item.enabled !== false, params: read.params, extraParams: read.extra,
      extra: Object.fromEntries(Object.entries(item).filter(([key]) => !MODIFIER_KNOWN.has(key))),
    };
  });
  if (new Set(entries.map((entry) => entry.id)).size !== entries.length) throw new NodeError(`Two modifiers on ${name} share an id.`);
  return entries;
}

function modifierToJson(entry: StackEntry): Record<string, unknown> {
  if (entry.type === "foreign") return { ...entry.raw };
  return {
    ...entry.extra, id: entry.id, kind: entry.kind, enabled: entry.enabled, params: { ...entry.extraParams, ...entry.params },
    ...(entry.uvs ? { uvs: uvsToText(entry.uvs) } : {}),
  };
}

/** The next free modifier id on a node, such as m3. */
export function nextModifierId(entries: readonly StackEntry[]): string {
  let highest = 0;
  for (const entry of entries) {
    const match = /^m(\d+)$/.exec(entry.id);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `m${highest + 1}`;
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
    return { ...node.extra, id: node.id, name: node.name, kind, params: { ...node.extraParams, ...node.params }, ...placed, ...keys, ...instanceToJson(node) };
  }
  const common = {
    transform, color: `#${node.color.toString(16).padStart(6, "0")}`, hidden: node.hidden, frozen: node.frozen,
    ...(node.modifiers.length ? { modifiers: node.modifiers.map(modifierToJson) } : {}),
    ...(node.material ? { material: node.material } : {}),
    ...(node.parent ? { parent: node.parent } : {}),
    ...(node.offset ? { offset: transformToJson(node.offset) } : {}),
    ...keys, ...instanceToJson(node),
    ...(node.warps?.length ? { warps: [...node.warps] } : {}),
    ...(node.skin ? { skin: { bind: [...node.skin.bind], inner: node.skin.inner, outer: node.skin.outer, bones: node.skin.bones.map((bone) => ({ node: bone.node, bind: [...bone.bind] })) } } : {}),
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

export function validName(name: string): boolean {
  return name.trim() !== "" && name.length <= 120 && !/[\u0000-\u001f\u007f]/.test(name);
}

const transformToJson = (transform: Transform) => ({ position: [...transform.position], rotation: [...transform.rotation], scale: [...transform.scale] });

/** A foreign node's transform as far as it can be read, so what hangs from it stands where it should; else none. */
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

/** The next free id such as n12; ids are never reused within a scene. */
export function nextNodeId(nodes: readonly SceneNode[]): string {
  let highest = 0;
  for (const node of nodes) {
    const match = /^n(\d+)$/.exec(node.id);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `n${highest + 1}`;
}

/** Max-style names: the next free three-digit number for the prefix (Box001, Box002, ...). */
export function nextNodeName(nodes: readonly SceneNode[], prefix: string): string {
  let highest = 0;
  for (const node of nodes) {
    if (!node.name.startsWith(prefix)) continue;
    const digits = node.name.slice(prefix.length);
    if (/^\d+$/.test(digits)) highest = Math.max(highest, Number(digits));
  }
  return `${prefix}${String(highest + 1).padStart(3, "0")}`;
}
