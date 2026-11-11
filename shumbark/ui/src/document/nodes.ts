/**
 * Scene nodes, as stored in the SCNE chunk: parametric objects, shapes, editable meshes, editable splines and lofts
 * (with modifier stacks and an optional material), lights, cameras, their targets, dummies and group heads, each with
 * a transform. A node may hang from a parent, and its transform is then relative to the parent's; controllers may
 * place it by other objects instead (see hierarchy/links.ts). An editable mesh's arrays live in a MESH chunk; the
 * node names them by a key. An editable spline's knots, and a loft's path and section shapes, are written in the node.
 * nodeJson.ts reads and writes them.
 */
import type { MorphChannel } from "../geometry/modifiers/morph";
import { type PolyMesh } from "../geometry/mesh/polymesh";
import { type ModifierKind } from "../geometry/modifiers/registry";
import { type ParamValues } from "../geometry/objects/params";
import { type PrimitiveKind } from "../geometry/objects/primitives";
import { type ParticleKind } from "../geometry/particles/systems";
import { type WarpKind } from "../geometry/particles/warps";
import { type Deformations } from "../geometry/shapes/loft";
import { type ShapeKind } from "../geometry/shapes/parametric";
import { type Shape, type Spline } from "../geometry/shapes/spline";
import type { LightProfile } from "../textures/ies";
import type { MaterialMap } from "../textures/maps";
import { type Motion, type NodeAnimation } from "./animation";
import { type LightKind } from "./lights";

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
  /** The faces they were made for (topologyKey of that mesh); files from 0.0.21 lack it and are checked by corner count alone. */
  readonly uvsTopology?: number;
  /** Corners of `uvs` whose UV vertices Unfold and Relax keep where they are, ascending; only with `uvs`. */
  readonly pins?: readonly number[];
  /** A Morph's channels, by slot. */
  readonly channels?: readonly MorphChannel[];
  /** An FFD's control points' moves, x, y and z each as fractions of its lattice's box; absent until one moves. */
  readonly lattice?: Float32Array;
  /** The map a Displace pushes by; absent, every point goes the whole Strength. */
  readonly map?: MaterialMap;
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
  /** An omni or spot light's light profile, which shapes its light as a real fixture's (see textures/ies.ts). */
  readonly profile?: LightProfile;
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
 * Weights that came with an imported file go in place of the envelopes while the mesh keeps their vertex count.
 */
export interface Skin {
  readonly bones: readonly { readonly node: string; readonly bind: readonly number[] }[];
  readonly bind: readonly number[];
  readonly inner: number;
  readonly outer: number;
  readonly weights?: SkinWeights;
}
/** For each vertex of the mesh a skin bends, four bones (by their place in its bones) and the share each moves it by. */
export interface SkinWeights { readonly bones: Uint16Array; readonly amounts: Float32Array }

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

export const MAX_NODES = 100000;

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

/** The next free modifier id on a node, such as m3. */
export function nextModifierId(entries: readonly StackEntry[]): string {
  let highest = 0;
  for (const entry of entries) {
    const match = /^m(\d+)$/.exec(entry.id);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `m${highest + 1}`;
}

export function validName(name: string): boolean {
  return name.trim() !== "" && name.length <= 120 && !/[\u0000-\u001f\u007f]/.test(name);
}

/** The next id after the highest, such as n12. Deleting the newest object frees its id again, so deleting clears the
 * references to what it removes (see removeNodes). */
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
