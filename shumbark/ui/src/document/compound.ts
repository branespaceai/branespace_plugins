/**
 * Objects made of other objects, and kept in step with them. A loft keeps copies of its path and section shapes;
 * with Instance it also follows the shapes it came from, so editing one of them (its knots, its parameters, its
 * modifiers) reshapes the loft after every edit, until that shape goes. Their animation does not reach the loft:
 * it follows the shapes as stored, not as they move. Instances and references are kept in step the same way:
 * whatever one of them shares changes in all of them (see Instance in nodes.ts).
 */
import type { Matrix4 } from "three";
import { evaluateNode } from "./evaluate";
import { FLAT_SCALE, FLAT_TWIST, LOFT_PARAMS, type Curve, type Deformations } from "../geometry/shapes/loft";
import { BOOLEAN_PARAMS } from "../geometry/mesh/csg";
import { geometryMatrix, worldMatrix } from "../hierarchy/links";
import { matrixTransform, transformMatrix } from "./transforms";
import { transformMesh } from "../geometry/mesh/polymesh";
import { defaults, type ParamValues } from "../geometry/objects/params";
import type { Shape } from "../geometry/shapes/spline";
import { removeNodes } from "./edits";
import {
  IDENTITY, isGeometry, isObject, isShapeNode, nextNodeId, nextNodeName, WIRE_COLORS, type BooleanNode, type GeometryNode, type LoftNode, type LoftPath, type LoftShape, type MeshNode,
  type ObjectNode, type SceneNode,
} from "./nodes";
import type { Scene } from "./scene";

/** How Get Path and Get Shape take a shape: a copy, the shape itself (its object goes), or a copy that follows it. */
export type LoftMode = "copy" | "move" | "instance";
export const LOFT_MODES: readonly (readonly [LoftMode, string])[] = [["move", "Move"], ["copy", "Copy"], ["instance", "Instance"]];

/** The shape a node offers a loft: what its stack ends as, when that is still a shape. */
export function shapeOf(node: SceneNode | undefined): Shape | undefined {
  return node && isShapeNode(node) ? evaluateNode(node).shape?.shape : undefined;
}

const find = (scene: Scene, id: string) => scene.nodes.find((node) => node.id === id);

/**
 * A new loft, named Loft001 and so on, where the path stands (its pivot, link and pivot offset), with `shapeId`'s
 * shape standing at `at` per cent along it; Move takes both originals away. Undefined when either is no shape.
 */
export function createLoft(scene: Scene, pathId: string, shapeId: string, at: number, mode: LoftMode, params: ParamValues = defaults(LOFT_PARAMS)): { scene: Scene; id: string } | undefined {
  const path = find(scene, pathId), section = find(scene, shapeId);
  const pathShape = shapeOf(path), sectionShape = shapeOf(section);
  if (!path || !isShapeNode(path) || !pathShape || !sectionShape) return undefined;
  const id = nextNodeId(scene.nodes);
  const follow = (node: string) => (mode === "instance" ? { node } : {});
  const loft: LoftNode = {
    type: "loft", id, name: nextNodeName(scene.nodes, "Loft"), params, path: { ...follow(pathId), shape: pathShape },
    sections: [{ at: clampAt(at), ...follow(shapeId), shape: sectionShape }], deformations: {},
    transform: path.transform, color: WIRE_COLORS[Number(id.slice(1)) % WIRE_COLORS.length]!, hidden: false, frozen: false, modifiers: [],
    ...(path.parent ? { parent: path.parent } : {}), ...(path.offset ? { offset: path.offset } : {}), extraParams: {}, extra: {},
  };
  const added = { ...scene, nodes: [...scene.nodes, loft] };
  return { scene: mode === "move" ? removeNodes(added, new Set([pathId, shapeId])) : added, id };
}

const clampAt = (at: number) => Math.min(100, Math.max(0, Math.round(at * 1000) / 1000));

function updateLoft(scene: Scene, id: string, change: (loft: LoftNode) => LoftNode): Scene {
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (node.id !== id || node.type !== "loft") return node;
    const next = change(node);
    if (next !== node) changed = true;
    return next;
  });
  return changed ? { ...scene, nodes } : scene;
}

/** Whether two matrices place alike, to a millionth of their larger entries. */
const sameMatrix = (a: Matrix4, b: Matrix4) =>
  a.elements.every((value, index) => Math.abs(value - b.elements[index]!) <= 1e-6 * Math.max(1, Math.abs(value), Math.abs(b.elements[index]!)));

/** How deep booleans nest in `node`: 0 for anything else. */
export const booleanDepth = (node: GeometryNode): number =>
  (node.type === "boolean" ? 1 + Math.max(booleanDepth(node.operands[0]), booleanDepth(node.operands[1])) : 0);

export const BOOLEAN_MODES: readonly (readonly [BooleanMode, string])[] = [["move", "Move"], ["copy", "Copy"]];

/** How Pick Operand B takes its object: away from the scene into the boolean, or a copy of it. */
export type BooleanMode = "move" | "copy";

/**
 * Boolean: operand A becomes a boolean of itself and B, keeping A's id, name, colour, material, links,
 * controllers and transform keys; each operand is placed in the boolean's space as it stands, its own links and
 * keys left behind. With Move, B leaves the scene. Undefined unless both are objects with geometry.
 */
export function createBoolean(scene: Scene, aId: string, bId: string, mode: BooleanMode, params: ParamValues = defaults(BOOLEAN_PARAMS)): Scene | undefined {
  const a = find(scene, aId), b = find(scene, bId);
  if (!a || !b || !isGeometry(a) || !isGeometry(b) || aId === bId || a.type === "particles" || b.type === "particles") return undefined;
  const inverse = worldMatrix(scene, aId).clone().invert();
  // Operand ids are unique within the boolean, whose operands may be booleans with operands of their own, and keep
  // to the 40 characters every id keeps to.
  const taken = new Set<string>();
  const gather = (node: GeometryNode): void => { taken.add(node.id); if (node.type === "boolean") { gather(node.operands[0]); gather(node.operands[1]); } };
  gather(a); gather(b);
  const operandId = (letter: string): string => {
    for (let count = 1; ; count += 1) {
      const id = `${aId.slice(0, 36)}_${letter}${count === 1 ? "" : count}`;
      if (!taken.has(id)) { taken.add(id); return id; }
    }
  };
  const operand = (node: GeometryNode, letter: string): GeometryNode => {
    const placing = inverse.clone().multiply(geometryMatrix(scene, node.id));
    const transform = matrixTransform(placing, node.transform.rotation);
    const id = operandId(letter);
    // A placing that skews (an operand turned inside one scaled unevenly) is no transform: the operand's mesh takes it.
    if (!sameMatrix(transformMatrix(transform), placing)) {
      const { uvs: _, ...mesh } = transformMesh(evaluateNode(node).mesh, placing);
      return { type: "mesh", id, name: node.name, mesh, transform: IDENTITY, color: node.color, hidden: false, frozen: false, modifiers: [], extra: {},
        ...(node.material ? { material: node.material } : {}) } satisfies MeshNode;
    }
    const own: Record<string, unknown> = { ...node, id };
    for (const key of ["parent", "offset", "animation", "motion", "ik", "instance", "skin", "warps"]) delete own[key];
    return { ...own, transform } as unknown as GeometryNode;
  };
  // A's keys of its transform, controllers and loops stay; those of its parameters and modifiers went with it into the operand.
  const { params: _, modifiers: __, ...moves } = a.animation ?? {};
  const made: BooleanNode = {
    type: "boolean", id: aId, name: a.name, params, operands: [operand(a, "a"), operand(b, "b")], transform: a.transform, color: a.color,
    hidden: a.hidden, frozen: a.frozen, modifiers: [], extraParams: {}, extra: {},
    ...(a.material ? { material: a.material } : {}), ...(a.parent ? { parent: a.parent } : {}), ...(Object.keys(moves).length ? { animation: moves } : {}),
    ...(a.motion ? { motion: a.motion } : {}), ...(a.ik ? { ik: a.ik } : {}), ...(a.warps ? { warps: a.warps } : {}),
  };
  const replaced = { ...scene, nodes: scene.nodes.map((node) => (node.id === aId ? made : node)) };
  return mode === "move" ? removeNodes(replaced, new Set([bId])) : replaced;
}

/** Get Shape on a loft: the shape stands at `at` per cent, in place of any shape already standing there. */
export function addLoftShape(scene: Scene, loftId: string, shapeId: string, at: number, mode: LoftMode): Scene {
  const shape = shapeOf(find(scene, shapeId));
  if (!shape || shapeId === loftId) return scene;
  const place = clampAt(at);
  const edited = updateLoft(scene, loftId, (loft) => ({
    ...loft, sections: [...loft.sections.filter((section) => section.at !== place), { at: place, ...(mode === "instance" ? { node: shapeId } : {}), shape }].sort((a, b) => a.at - b.at),
  }));
  return mode === "move" && edited !== scene ? removeNodes(edited, new Set([shapeId])) : edited;
}

/** Get Path on a loft: it runs along another shape from now on. */
export function setLoftPath(scene: Scene, loftId: string, pathId: string, mode: LoftMode): Scene {
  const shape = shapeOf(find(scene, pathId));
  if (!shape || pathId === loftId) return scene;
  const edited = updateLoft(scene, loftId, (loft) => ({ ...loft, path: { ...(mode === "instance" ? { node: pathId } : {}), shape } }));
  return mode === "move" && edited !== scene ? removeNodes(edited, new Set([pathId])) : edited;
}

/** The section at index `index` moved along the path, or taken off it. */
export function moveLoftShape(scene: Scene, loftId: string, index: number, at: number): Scene {
  return updateLoft(scene, loftId, (loft) => {
    const section = loft.sections[index];
    if (!section || section.at === clampAt(at)) return loft;
    return { ...loft, sections: loft.sections.map((item, position) => (position === index ? { ...item, at: clampAt(at) } : item)).sort((a, b) => a.at - b.at) };
  });
}

export function removeLoftShape(scene: Scene, loftId: string, index: number): Scene {
  return updateLoft(scene, loftId, (loft) => (loft.sections[index] ? { ...loft, sections: loft.sections.filter((_, position) => position !== index) } : loft));
}

/** A deformation switched on or off, or given new points; a curve never edited starts flat. */
export function setDeformation(scene: Scene, loftId: string, kind: keyof Deformations, change: { on?: boolean; points?: Curve }): Scene {
  return updateLoft(scene, loftId, (loft) => {
    const current = loft.deformations[kind] ?? { on: false, points: kind === "scale" ? FLAT_SCALE : FLAT_TWIST };
    const next = { on: change.on ?? current.on, points: change.points ?? current.points };
    if (next.on === current.on && next.points === current.points && loft.deformations[kind]) return loft;
    return { ...loft, deformations: { ...loft.deformations, [kind]: next } };
  });
}

/** Whether two shapes have the same knots, for telling a shape that was only rebuilt from one that changed. */
function sameShape(a: Shape, b: Shape): boolean {
  if (a === b) return true;
  if (a.splines.length !== b.splines.length) return false;
  return a.splines.every((spline, index) => {
    const other = b.splines[index]!;
    return spline.closed === other.closed && spline.knots.length === other.knots.length && spline.knots.every((knot, at) => {
      const peer = other.knots[at]!;
      return knot.type === peer.type && [0, 1, 2].every((axis) => knot.point[axis] === peer.point[axis] && knot.in[axis] === peer.in[axis] && knot.out[axis] === peer.out[axis]);
    });
  });
}

/** A loft source brought up to date with the node it follows; itself when that node is gone or unchanged. */
function followed<S extends LoftPath>(source: S, nodes: ReadonlyMap<string, SceneNode>): S {
  if (!source.node) return source;
  const shape = shapeOf(nodes.get(source.node));
  return shape && !sameShape(shape, source.shape) ? { ...source, shape } : source;
}

/**
 * The scene after an edit, with what follows other objects brought up to date: instances share what changed in
 * any of them, then lofts take on their followed shapes as they now stand. `before` is the scene the edit started
 * from; only what changed since is looked at.
 */
export function keepDerived(before: Scene, after: Scene): Scene {
  return before === after ? after : keepLofts(before, keepInstances(before, after));
}

/** What an instance keeps of its own when it takes on another member's base object or stack. */
const OWN_KEYS = ["id", "name", "transform", "color", "hidden", "frozen", "material", "parent", "offset", "motion", "instance", "skin", "ik", "warps", "extra"] as const;
const BASE_KEYS = ["type", "kind", "params", "extraParams", "mesh", "shape", "path", "sections", "deformations"] as const;
type Loose = Record<string, unknown>;
const field = (node: ObjectNode, key: string) => (node as unknown as Loose)[key];
const keysOf = (node: ObjectNode) => node.animation as Loose | undefined;

/** `member` made of `source`'s base object (and with `stack` its modifier stack), with what it keeps of its own. */
function sharing(member: ObjectNode, source: ObjectNode, stack: boolean): ObjectNode {
  const out: Loose = { ...(source as unknown as Loose) };
  for (const key of [...OWN_KEYS, ...(stack ? [] : ["modifiers"])]) {
    if (key in member) out[key] = field(member, key); else delete out[key];
  }
  // Its own keys of the transform and controllers stay; those of the parameters, and with the stack of the modifiers,
  // come along, with what those tracks do out of range.
  const own = keysOf(member) ?? {}, from = keysOf(source) ?? {};
  const shared = (track: string) => track.startsWith("param/") || (stack && track.startsWith("modifier/"));
  const animation: Loose = { ...own, params: from.params, ...(stack ? { modifiers: from.modifiers } : {}), ranges: rangesOf(own, from, shared) };
  for (const key of Object.keys(animation)) if (animation[key] === undefined) delete animation[key];
  if (Object.keys(animation).length) out.animation = animation; else delete out.animation;
  if (!("modifiers" in out) && isGeometry(source)) out.modifiers = [];
  return out as unknown as ObjectNode;
}

/** The out-of-range types of `own`'s tracks, those that `shared` names taken from `from` instead; undefined for none. */
function rangesOf(own: Loose, from: Loose, shared: (track: string) => boolean): Loose | undefined {
  const entries = [...Object.entries((own.ranges as Loose | undefined) ?? {}).filter(([track]) => !shared(track)),
    ...Object.entries((from.ranges as Loose | undefined) ?? {}).filter(([track]) => shared(track))];
  return entries.length ? Object.fromEntries(entries) : undefined;
}
const rangesChanged = (was: ObjectNode, now: ObjectNode, prefix: string) => {
  const of = (node: ObjectNode) => Object.entries((keysOf(node)?.ranges as Loose | undefined) ?? {}).filter(([track]) => track.startsWith(prefix));
  return JSON.stringify(of(was)) !== JSON.stringify(of(now));
};
const baseChanged = (was: ObjectNode, now: ObjectNode) =>
  BASE_KEYS.some((key) => field(was, key) !== field(now, key)) || keysOf(was)?.params !== keysOf(now)?.params || rangesChanged(was, now, "param/");
const stackChanged = (was: ObjectNode, now: ObjectNode) =>
  field(was, "modifiers") !== field(now, "modifiers") || keysOf(was)?.modifiers !== keysOf(now)?.modifiers || rangesChanged(was, now, "modifier/");
const instanceOf = (node: SceneNode) => (isObject(node) && node.type !== "group" && node.type !== "target" ? node.instance : undefined);

/** Instances and references after an edit, each taking on what another member of its group changed in it. */
function keepInstances(before: Scene, after: Scene): Scene {
  const previous = new Map(before.nodes.map((node) => [node.id, node]));
  // The first member of each group that the edit changed, for its base object and for its stack.
  const bases = new Map<string, ObjectNode>(), stacks = new Map<string, ObjectNode>();
  for (const node of after.nodes) {
    const instance = instanceOf(node), was = previous.get(node.id);
    if (!instance || !was || was === node || !isObject(was) || !isObject(node)) continue;
    if (!bases.has(instance.group) && baseChanged(was, node)) bases.set(instance.group, node);
    if (!instance.reference && !stacks.has(instance.group) && stackChanged(was, node)) stacks.set(instance.group, node);
  }
  if (bases.size === 0 && stacks.size === 0) return after;
  const nodes = after.nodes.map((node): SceneNode => {
    const instance = instanceOf(node);
    if (!instance || !isObject(node)) return node;
    let next: ObjectNode = node;
    const base = bases.get(instance.group), stack = instance.reference ? undefined : stacks.get(instance.group);
    if (base && base !== node) next = sharing(next, base, false);
    if (stack && stack !== node) next = withStack(next, stack);
    return next;
  });
  return { ...after, nodes };
}

/** `member` with `source`'s modifier stack and its keys in place of its own. */
function withStack(member: ObjectNode, source: ObjectNode): ObjectNode {
  const { animation: _, ...rest } = member as unknown as Loose;
  const keys: Loose = { ...keysOf(member), modifiers: keysOf(source)?.modifiers,
    ranges: rangesOf(keysOf(member) ?? {}, keysOf(source) ?? {}, (track) => track.startsWith("modifier/")) };
  for (const key of ["modifiers", "ranges"]) if (keys[key] === undefined) delete keys[key];
  return { ...rest, modifiers: field(source, "modifiers"), ...(Object.keys(keys).length ? { animation: keys } : {}) } as unknown as ObjectNode;
}

function keepLofts(before: Scene, after: Scene): Scene {
  if (!after.nodes.some((node) => node.type === "loft")) return after;
  const nodes = new Map(after.nodes.map((node) => [node.id, node]));
  const previous = new Map(before.nodes.map((node) => [node.id, node]));
  // Only sources that changed in this edit can change a loft (and a loft that is new takes what it was given).
  const touched = new Set(after.nodes.filter((node) => previous.get(node.id) !== node).map((node) => node.id));
  if (touched.size === 0) return after;
  let changed = false;
  const next = after.nodes.map((node): SceneNode => {
    if (node.type !== "loft") return node;
    const watches = [node.path.node, ...node.sections.map((section) => section.node)].some((id) => id !== undefined && touched.has(id));
    if (!watches) return node;
    const path = followed(node.path, nodes);
    const sections = node.sections.map((section) => followed<LoftShape>(section, nodes));
    if (path === node.path && sections.every((section, index) => section === node.sections[index])) return node;
    changed = true;
    return { ...node, path, sections } satisfies GeometryNode;
  });
  return changed ? { ...after, nodes: next } : after;
}
