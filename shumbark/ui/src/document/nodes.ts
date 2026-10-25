/** Scene nodes: a parametric object recipe with a transform, as stored in the SCNE chunk. */
import { readParams, ParamError, type ParamValues } from "../geometry/objects/params";
import { isPrimitiveKind, PRIMITIVES, type PrimitiveKind } from "../geometry/objects/primitives";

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
  /** Parameters and fields from a newer release, written back unchanged. */
  readonly extraParams: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** A node of a kind this release does not know; it is shown in lists and saved back verbatim. */
export interface ForeignNode { readonly type: "foreign"; readonly id: string; readonly name: string; readonly kind: string; readonly raw: Readonly<Record<string, unknown>> }

export type SceneNode = PrimitiveNode | ForeignNode;

export class NodeError extends Error {}

export const MAX_NODES = 100000;
const ID = /^[A-Za-z0-9_-]{1,40}$/;
const COLOR = /^#[0-9a-f]{6}$/i;
const KNOWN = new Set(["id", "name", "kind", "params", "transform", "color", "hidden", "frozen"]);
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

export function nodeFromJson(value: unknown): SceneNode {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError("A scene node is malformed.");
  const item = value as Record<string, unknown>;
  const id = typeof item.id === "string" && ID.test(item.id) ? item.id : undefined;
  const name = typeof item.name === "string" ? item.name : "";
  if (!id) throw new NodeError("A scene node has no valid id.");
  if (!isPrimitiveKind(item.kind)) return { type: "foreign", id, name: name || id, kind: String(item.kind ?? "unknown"), raw: item };
  if (!validName(name)) throw new NodeError(`Node ${id} has an invalid name.`);
  const params = item.params === undefined ? {} : item.params;
  if (params === null || typeof params !== "object" || Array.isArray(params)) throw new NodeError(`Node ${name} has malformed parameters.`);
  let read;
  try {
    read = readParams(PRIMITIVES[item.kind].params, params as Record<string, unknown>);
  } catch (error) {
    throw new NodeError(`${name}: ${error instanceof ParamError ? error.message : "invalid parameters."}`);
  }
  if (typeof item.color !== "string" || !COLOR.test(item.color)) throw new NodeError(`Node ${name} has an invalid colour.`);
  for (const flag of ["hidden", "frozen"]) {
    if (item[flag] !== undefined && typeof item[flag] !== "boolean") throw new NodeError(`Node ${name} has an invalid ${flag} flag.`);
  }
  return {
    type: "primitive", id, name, kind: item.kind, params: read.params, transform: transformFromJson(item.transform, name),
    color: Number.parseInt(item.color.slice(1), 16), hidden: item.hidden === true, frozen: item.frozen === true,
    extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))),
  };
}

export function nodeToJson(node: SceneNode): Record<string, unknown> {
  if (node.type === "foreign") return { ...node.raw };
  return {
    ...node.extra, id: node.id, name: node.name, kind: node.kind, params: { ...node.extraParams, ...node.params },
    transform: { position: [...node.transform.position], rotation: [...node.transform.rotation], scale: [...node.transform.scale] },
    color: `#${node.color.toString(16).padStart(6, "0")}`, hidden: node.hidden, frozen: node.frozen,
  };
}

export function validName(name: string): boolean {
  return name.trim() !== "" && name.length <= 120 && !/[\u0000-\u001f\u007f]/.test(name);
}

function transformFromJson(value: unknown, name: string): Transform {
  if (value === undefined) return IDENTITY;
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new NodeError(`Node ${name} has a malformed transform.`);
  const item = value as Record<string, unknown>;
  const vector = (key: string, fallback: Vec3, check: (v: number) => boolean): Vec3 => {
    const raw = item[key];
    if (raw === undefined) return fallback;
    if (!Array.isArray(raw) || raw.length !== 3 || !raw.every((v) => typeof v === "number" && Number.isFinite(v) && check(v))) {
      throw new NodeError(`Node ${name} has an invalid ${key}.`);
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
