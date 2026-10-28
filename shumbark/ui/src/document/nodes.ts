/**
 * Scene nodes, as stored in the SCNE chunk: parametric objects, shapes, editable meshes and editable splines (with
 * modifier stacks and an optional material), lights, cameras, dummies and group heads, each with a transform. A
 * node may hang from a parent, and its transform is then relative to the parent's (see hierarchy/links.ts). An
 * editable mesh's arrays live in a MESH chunk; the node names them by a key. An editable spline's knots are
 * written in the node itself.
 */
import type { PolyMesh } from "../geometry/mesh/polymesh";
import { isModifierKind, MODIFIERS, type ModifierKind } from "../geometry/modifiers/registry";
import { readParams, ParamError, type ParamSpec, type ParamValues } from "../geometry/objects/params";
import { isPrimitiveKind, PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";
import { isShapeKind, SHAPE_PARAMS, SHAPES, type ShapeKind } from "../geometry/shapes/parametric";
import { KNOT_TYPES, makeKnot, type Knot, type KnotType, type Shape, type Spline } from "../geometry/shapes/spline";
import { AnimationError, animationFromJson, animationToJson, modifierSpecs, type NodeAnimation, type TransformChannel } from "./animation";
import { CAMERA_KIND, CAMERA_PARAMS, DUMMY_KIND, DUMMY_PARAMS, GROUP_KIND, LIGHT_FILE_KINDS, LIGHT_KINDS, LIGHT_PARAMS, type LightKind } from "./lights";

export type Vec3 = readonly [number, number, number];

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
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}
export const SPLINE_KIND = "editable_spline";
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
  readonly extraParams: Readonly<Record<string, unknown>>;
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
  readonly extra: Readonly<Record<string, unknown>>;
}

/** A node of a kind this release does not know; it is shown in lists and saved back verbatim. */
export interface ForeignNode { readonly type: "foreign"; readonly id: string; readonly name: string; readonly kind: string; readonly raw: Readonly<Record<string, unknown>> }

/** Everything that has geometry: drawn as surfaces (or, for shapes, as lines), modified and given materials alike. */
export type GeometryNode = PrimitiveNode | MeshNode | ShapeNode | SplineNode;
/** Everything this release knows: selected, transformed, linked, hidden, frozen, cloned and deleted alike. */
export type ObjectNode = GeometryNode | LightNode | CameraNode | DummyNode | GroupNode;
export type SceneNode = ObjectNode | ForeignNode;
export const isGeometry = (node: SceneNode): node is GeometryNode => node.type === "primitive" || node.type === "mesh" || node.type === "shape" || node.type === "spline";
/** Parametric shapes and editable splines, whose stacks start from splines. */
export const isShapeNode = (node: SceneNode): node is ShapeNode | SplineNode => node.type === "shape" || node.type === "spline";
export const isObject = (node: SceneNode): node is ObjectNode => node.type !== "foreign";

export class NodeError extends Error {}

export const MAX_NODES = 100000;
const ID = /^[A-Za-z0-9_-]{1,40}$/;
const COLOR = /^#[0-9a-f]{6}$/i;
const KNOWN = new Set(["id", "name", "kind", "params", "transform", "color", "hidden", "frozen", "modifiers", "material", "parent", "offset", "animation"]);
const MESH_KNOWN = new Set(["id", "name", "kind", "mesh", "transform", "color", "hidden", "frozen", "modifiers", "material", "parent", "offset", "animation"]);
const SPLINE_KNOWN = new Set([...KNOWN, "splines"]);
const MAX_SPLINES = 100000;
const PLAIN_KNOWN = new Set(["id", "name", "kind", "params", "transform", "hidden", "frozen", "parent", "animation"]);
const GROUP_KNOWN = new Set(["id", "name", "kind", "open", "transform", "hidden", "frozen", "parent", "animation"]);
const LIGHT_BY_FILE_KIND = new Map(LIGHT_KINDS.map((kind) => [LIGHT_FILE_KINDS[kind], kind]));
const MODIFIER_KNOWN = new Set(["id", "kind", "enabled", "params"]);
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
export function nodeFromJson(value: unknown, meshes: ReadonlyMap<string, PolyMesh> = new Map()): SceneNode {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError("A scene node is malformed.");
  const item = value as Record<string, unknown>;
  const id = typeof item.id === "string" && ID.test(item.id) ? item.id : undefined;
  const name = typeof item.name === "string" ? item.name : "";
  if (!id) throw new NodeError("A scene node has no valid id.");
  const isMesh = item.kind === MESH_KIND, isSpline = item.kind === SPLINE_KIND;
  const light = LIGHT_BY_FILE_KIND.get(String(item.kind));
  const isCamera = item.kind === CAMERA_KIND, isDummy = item.kind === DUMMY_KIND, isGroup = item.kind === GROUP_KIND;
  if (!isMesh && !isSpline && !light && !isCamera && !isDummy && !isGroup && !isPrimitiveKind(item.kind) && !isShapeKind(item.kind)) {
    return { type: "foreign", id, name: name || id, kind: String(item.kind ?? "unknown"), raw: item };
  }
  if (!validName(name)) throw new NodeError(`Node ${id} has an invalid name.`);
  for (const flag of ["hidden", "frozen"]) {
    if (item[flag] !== undefined && typeof item[flag] !== "boolean") throw new NodeError(`Node ${name} has an invalid ${flag} flag.`);
  }
  if (item.parent !== undefined && (typeof item.parent !== "string" || !ID.test(item.parent) || item.parent === id)) throw new NodeError(`Node ${name} names an invalid parent.`);
  const placed = {
    id, name, transform: transformFromJson(item.transform, name), hidden: item.hidden === true, frozen: item.frozen === true,
    ...(typeof item.parent === "string" ? { parent: item.parent } : {}),
  };
  if (isGroup) {
    if (item.open !== undefined && typeof item.open !== "boolean") throw new NodeError(`Group ${name} has an invalid open flag.`);
    const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !GROUP_KNOWN.has(key)));
    return { type: "group", ...placed, ...readAnimation(item.animation, name, [], []), open: item.open === true, extra };
  }
  if (light || isCamera || isDummy) {
    const specs = light ? LIGHT_PARAMS[light] : isCamera ? CAMERA_PARAMS : DUMMY_PARAMS;
    const read = readStoredParams(specs, item.params, name);
    const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !PLAIN_KNOWN.has(key)));
    const keyed = { ...placed, ...readAnimation(item.animation, name, specs, []), params: read.params, extraParams: read.extra, extra };
    return light ? { type: "light", ...keyed, kind: light } : isCamera ? { type: "camera", ...keyed } : { type: "dummy", ...keyed };
  }
  if (typeof item.color !== "string" || !COLOR.test(item.color)) throw new NodeError(`Node ${name} has an invalid colour.`);
  if (item.material !== undefined && (typeof item.material !== "string" || !ID.test(item.material))) throw new NodeError(`Node ${name} names an invalid material.`);
  const modifiers = modifiersFromJson(item.modifiers, name);
  const common = {
    ...placed, color: Number.parseInt(item.color.slice(1), 16), modifiers,
    ...(typeof item.material === "string" ? { material: item.material } : {}),
    ...(item.offset === undefined ? {} : { offset: transformFromJson(item.offset, name, "pivot offset") }),
  };
  if (isMesh) {
    const mesh = typeof item.mesh === "string" ? meshes.get(item.mesh) : undefined;
    if (!mesh) throw new NodeError(`The mesh data of ${name} is missing from the file.`);
    return { type: "mesh", ...common, ...readAnimation(item.animation, name, [], modifiers), mesh, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !MESH_KNOWN.has(key))) };
  }
  if (isSpline) {
    const read = readStoredParams(SHAPE_PARAMS, item.params, name);
    return {
      type: "spline", ...common, ...readAnimation(item.animation, name, SHAPE_PARAMS, modifiers), shape: splinesFromJson(item.splines, name), params: read.params,
      extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !SPLINE_KNOWN.has(key))),
    };
  }
  if (isShapeKind(item.kind)) {
    const kind = item.kind;
    const read = readStoredParams(SHAPES[kind].params, item.params, name);
    return {
      type: "shape", ...common, ...readAnimation(item.animation, name, SHAPES[kind].params, modifiers), kind, params: read.params,
      extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))),
    };
  }
  const kind = item.kind as PrimitiveKind;
  const read = readStoredParams(PRIMITIVES[kind].params, item.params, name);
  return {
    type: "primitive", ...common, ...readAnimation(item.animation, name, PRIMITIVES[kind].params, modifiers), kind, params: read.params,
    extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))),
  };
}

const VECTOR_CHECKS: Readonly<Record<TransformChannel, (value: number) => boolean>> = {
  position: (value) => Math.abs(value) <= COORDINATE_LIMIT,
  rotation: (value) => Math.abs(value) <= 1e6,
  scale: (value) => Math.abs(value) >= SCALE_RANGE.min && Math.abs(value) <= SCALE_RANGE.max,
};

/** An object's keys, checked as strictly as its stored values; none gives no field at all. */
function readAnimation(value: unknown, name: string, params: readonly ParamSpec[], modifiers: readonly StackEntry[]): { animation?: NodeAnimation } {
  try {
    const animation = animationFromJson(value, name, {
      vector: (channel, vector) => vector.every(VECTOR_CHECKS[channel]), params,
      modifier: (id) => modifierSpecs(modifiers.find((entry) => entry.id === id)),
    });
    return animation ? { animation } : {};
  } catch (error) {
    throw new NodeError(error instanceof AnimationError ? error.message : `The animation of ${name} is malformed.`);
  }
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
    return {
      type: "modifier", id: item.id, kind: item.kind, enabled: item.enabled !== false, params: read.params, extraParams: read.extra,
      extra: Object.fromEntries(Object.entries(item).filter(([key]) => !MODIFIER_KNOWN.has(key))),
    };
  });
  if (new Set(entries.map((entry) => entry.id)).size !== entries.length) throw new NodeError(`Two modifiers on ${name} share an id.`);
  return entries;
}

function modifierToJson(entry: StackEntry): Record<string, unknown> {
  if (entry.type === "foreign") return { ...entry.raw };
  return { ...entry.extra, id: entry.id, kind: entry.kind, enabled: entry.enabled, params: { ...entry.extraParams, ...entry.params } };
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
  // Files without keys, modifiers, materials or links stay as they were before those existed.
  const keys = node.animation ? { animation: animationToJson(node.animation) } : {};
  const placed = { transform, hidden: node.hidden, frozen: node.frozen, ...(node.parent ? { parent: node.parent } : {}) };
  if (node.type === "group") return { ...node.extra, id: node.id, name: node.name, kind: GROUP_KIND, open: node.open, ...placed, ...keys };
  if (node.type === "light" || node.type === "camera" || node.type === "dummy") {
    const kind = node.type === "light" ? LIGHT_FILE_KINDS[node.kind] : node.type === "camera" ? CAMERA_KIND : DUMMY_KIND;
    return { ...node.extra, id: node.id, name: node.name, kind, params: { ...node.extraParams, ...node.params }, ...placed, ...keys };
  }
  const common = {
    transform, color: `#${node.color.toString(16).padStart(6, "0")}`, hidden: node.hidden, frozen: node.frozen,
    ...(node.modifiers.length ? { modifiers: node.modifiers.map(modifierToJson) } : {}),
    ...(node.material ? { material: node.material } : {}),
    ...(node.parent ? { parent: node.parent } : {}),
    ...(node.offset ? { offset: transformToJson(node.offset) } : {}),
    ...keys,
  };
  if (node.type === "mesh") {
    if (!meshKey) throw new NodeError(`The mesh of ${node.name} has nowhere to be written.`);
    return { ...node.extra, id: node.id, name: node.name, kind: MESH_KIND, mesh: meshKey(node.mesh), ...common };
  }
  if (node.type === "spline") {
    return { ...node.extra, id: node.id, name: node.name, kind: SPLINE_KIND, splines: splinesToJson(node.shape), params: { ...node.extraParams, ...node.params }, ...common };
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
