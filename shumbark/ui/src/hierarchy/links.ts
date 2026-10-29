/**
 * Links between objects. An object may hang from a parent; its transform is then relative to the parent's,
 * so it follows the parent wherever the parent moves, turns, scales or is animated to. Controllers may place it
 * by other objects as well: a path it follows, a target it looks at (see motion.ts). Geometry may also sit
 * apart from its pivot by an offset, which its children do not follow. Where everything stands in the world
 * is worked out once per scene and shared; an object whose transform, offset and parent's placement did not
 * change keeps its matrices, so viewports and renders can tell by identity what moved. The matrices handed
 * out are shared: read them, never change them.
 */
import { Matrix4, Vector3 } from "three";
import { isGeometry, type ForeignNode, type ObjectNode, type SceneNode, type Transform } from "../document/nodes";
import { foreignTransform } from "../document/nodeJson";
import type { Scene } from "../document/scene";
import { matrixTransform, transformMatrix } from "../document/transforms";
import { fitParam } from "../geometry/objects/params";
import { CAMERA_PARAMS } from "../document/lights";
import { controlledWorld, motionSources } from "./motion";

/** Links nest at most this deep, so walking them never runs away. */
export const MAX_LINK_DEPTH = 1000;

export const parentOf = (node: SceneNode): string | undefined =>
  node.type === "foreign" ? (typeof node.raw.parent === "string" ? node.raw.parent : undefined) : node.parent;

const foreignTransforms = new WeakMap<ForeignNode, Transform>();
function transformOf(node: SceneNode): Transform {
  if (node.type !== "foreign") return node.transform;
  let transform = foreignTransforms.get(node);
  if (!transform) { transform = foreignTransform(node); foreignTransforms.set(node, transform); }
  return transform;
}
const offsetOf = (node: SceneNode): Transform | undefined => (isGeometry(node) ? node.offset : undefined);

/** What is wrong with a scene's links, or undefined: every parent is in the scene, and links neither loop nor nest too deeply. */
export function linkProblem(nodes: readonly SceneNode[]): string | undefined {
  const byId = new Map(nodes.map((node) => [node.id, node]));
  const depths = new Map<string, number>();
  for (const node of nodes) {
    // Up to a node whose depth is known, or to the top; then down again, giving each node its depth.
    const path: SceneNode[] = [];
    const seen = new Set<string>();
    let at: SceneNode | undefined = node;
    while (at && !depths.has(at.id)) {
      if (seen.has(at.id)) return `${at.name} is linked to itself through its parents.`;
      seen.add(at.id);
      path.push(at);
      const parent = parentOf(at);
      if (parent === undefined) { at = undefined; break; }
      const next = byId.get(parent);
      if (!next) return `${at.name} is linked to an object that is missing from the scene.`;
      at = next;
    }
    let depth = at ? depths.get(at.id)! : -1;
    for (let index = path.length - 1; index >= 0; index -= 1) {
      depth += 1;
      if (depth >= MAX_LINK_DEPTH) return `The links nest more than ${MAX_LINK_DEPTH} deep.`;
      depths.set(path[index]!.id, depth);
    }
  }
  return undefined;
}

interface Tree { readonly byId: ReadonlyMap<string, SceneNode>; readonly children: ReadonlyMap<string, readonly string[]> }
const trees = new WeakMap<readonly SceneNode[], Tree>();
function treeOf(scene: Pick<Scene, "nodes">): Tree {
  let tree = trees.get(scene.nodes);
  if (!tree) {
    const byId = new Map(scene.nodes.map((node) => [node.id, node]));
    const children = new Map<string, string[]>();
    for (const node of scene.nodes) {
      const parent = parentOf(node);
      if (parent === undefined || !byId.has(parent)) continue;
      const list = children.get(parent);
      if (list) list.push(node.id); else children.set(parent, [node.id]);
    }
    tree = { byId, children };
    trees.set(scene.nodes, tree);
  }
  return tree;
}

export const nodeById = (scene: Pick<Scene, "nodes">, id: string): SceneNode | undefined => treeOf(scene).byId.get(id);
/** What hangs straight from `id`, in scene order. */
export const childrenOf = (scene: Pick<Scene, "nodes">, id: string): readonly string[] => treeOf(scene).children.get(id) ?? [];

/** Everything that hangs from `id`, however deep, parents before their children. */
export function descendantsOf(scene: Pick<Scene, "nodes">, id: string): string[] {
  const out: string[] = [];
  const stack = [...childrenOf(scene, id)].reverse();
  while (stack.length > 0 && out.length <= scene.nodes.length) {
    const next = stack.pop()!;
    out.push(next);
    stack.push(...[...childrenOf(scene, next)].reverse());
  }
  return out;
}

/** The parents above `id`, the nearest first. */
export function ancestorsOf(scene: Pick<Scene, "nodes">, id: string): string[] {
  const out: string[] = [];
  const node = nodeById(scene, id);
  let parent = node && parentOf(node);
  while (parent !== undefined && out.length < MAX_LINK_DEPTH) {
    const node = nodeById(scene, parent);
    if (!node) break;
    out.push(parent);
    parent = parentOf(node);
  }
  return out;
}

/** Whether `id` is `ancestor` or hangs from it, however deep. */
export const isWithin = (scene: Pick<Scene, "nodes">, id: string, ancestor: string): boolean => id === ancestor || ancestorsOf(scene, id).includes(ancestor);

/** How many levels hang below `id`: 0 when nothing does. */
export function heightOf(scene: Pick<Scene, "nodes">, id: string): number {
  let height = 0;
  const stack: [string, number][] = childrenOf(scene, id).map((child) => [child, 1]);
  while (stack.length > 0) {
    const [at, depth] = stack.pop()!;
    height = Math.max(height, depth);
    if (depth < MAX_LINK_DEPTH) for (const child of childrenOf(scene, at)) stack.push([child, depth + 1]);
  }
  return height;
}

/** The objects among `ids` that move by themselves: those none of whose parents is among `ids` as well. */
export function topLevel(scene: Pick<Scene, "nodes">, ids: readonly string[]): string[] {
  const chosen = new Set(ids);
  return ids.filter((id) => !ancestorsOf(scene, id).some((above) => chosen.has(above)));
}

/** Every node, parents before what hangs from them and otherwise in scene order, with how deep it hangs. */
export function treeOrder(scene: Pick<Scene, "nodes">): { readonly node: SceneNode; readonly depth: number }[] {
  const tree = treeOf(scene);
  const out: { node: SceneNode; depth: number }[] = [];
  const visit = (node: SceneNode, depth: number) => {
    out.push({ node, depth });
    for (const child of tree.children.get(node.id) ?? []) visit(tree.byId.get(child)!, depth + 1);
  };
  for (const node of scene.nodes) {
    const parent = parentOf(node);
    if (parent === undefined || !tree.byId.has(parent)) visit(node, 0);
  }
  return out;
}

/** What a node stands where it does by: its parent, and the objects its controllers place it by. */
export function dependenciesOf(node: SceneNode): string[] {
  const parent = parentOf(node);
  return parent === undefined ? motionSources(node) : [parent, ...motionSources(node)];
}

/** Whether `id` is `other`, or stands where it does by it through links and controllers, however deep. */
export function dependsOn(scene: Pick<Scene, "nodes">, id: string, other: string): boolean {
  const seen = new Set<string>();
  const waiting = [id];
  while (waiting.length > 0) {
    const at = waiting.pop()!;
    if (at === other) return true;
    if (seen.has(at)) continue;
    seen.add(at);
    const node = nodeById(scene, at);
    if (node) waiting.push(...dependenciesOf(node));
  }
  return false;
}

/**
 * What is wrong with a scene's controllers, or undefined: each places its object by one in the scene, and no
 * object stands by itself through links and controllers, nor more than the links' limit deep.
 */
export function motionProblem(nodes: readonly SceneNode[]): string | undefined {
  if (!nodes.some((node) => motionSources(node).length > 0)) return undefined;
  const byId = new Map(nodes.map((node) => [node.id, node]));
  for (const node of nodes) if (motionSources(node).some((source) => !byId.has(source))) return `${node.name} follows or looks at an object that is missing from the scene.`;
  const depths = new Map<string, number>();
  const open = new Set<string>();
  for (const start of nodes) {
    if (depths.has(start.id)) continue;
    // Depth first, without recursion: each entry waits for its dependencies' depths.
    const stack = [{ node: start, next: 0, needs: dependenciesOf(start).filter((id) => byId.has(id)) }];
    open.add(start.id);
    while (stack.length > 0) {
      const top = stack.at(-1)!;
      if (top.next < top.needs.length) {
        const id = top.needs[top.next++]!;
        if (open.has(id)) return `${byId.get(id)!.name} stands by itself through its links and controllers.`;
        if (depths.has(id)) continue;
        const node = byId.get(id)!;
        open.add(id);
        stack.push({ node, next: 0, needs: dependenciesOf(node).filter((need) => byId.has(need)) });
        continue;
      }
      stack.pop();
      open.delete(top.node.id);
      const depth = top.needs.reduce((deepest, id) => Math.max(deepest, depths.get(id)! + 1), 0);
      if (depth >= MAX_LINK_DEPTH) return `The links and controllers nest more than ${MAX_LINK_DEPTH} deep.`;
      depths.set(top.node.id, depth);
    }
  }
  return undefined;
}

interface Placement {
  /** Pivot to world. */
  readonly world: Matrix4;
  /** Geometry to world: the world matrix with the pivot offset. */
  readonly geometry: Matrix4;
}
const placements = new WeakMap<readonly SceneNode[], Map<string, Placement>>();
/**
 * The last placement made for each id, with what it was made from (its controllers and what they place it by
 * among that), so an unchanged object keeps its matrices from scene to scene.
 */
const made = new Map<string, { transform: Transform; offset: Transform | undefined; parent: Matrix4 | undefined; sources: readonly unknown[]; placement: Placement }>();
const NOWHERE: Placement = { world: new Matrix4(), geometry: new Matrix4() };

function placementOf(scene: Pick<Scene, "nodes">, id: string, depth = 0): Placement {
  let map = placements.get(scene.nodes);
  if (!map) { map = new Map(); placements.set(scene.nodes, map); }
  const done = map.get(id);
  if (done) return done;
  const node = nodeById(scene, id);
  if (!node) return NOWHERE;
  // Links and controllers that loop or run too deep never reach a scene from a file; an edit that made one
  // places the rest at the top, or by its own transform.
  const deeper = (other: string) => (depth < MAX_LINK_DEPTH && nodeById(scene, other) ? placementOf(scene, other, depth + 1) : undefined);
  const parentId = parentOf(node);
  const parent = parentId !== undefined ? deeper(parentId)?.world : undefined;
  const transform = transformOf(node), offset = offsetOf(node);
  const motion = node.type === "foreign" ? undefined : node.motion;
  const sources = motion ? [motion, ...motionSources(node).flatMap((source) => [nodeById(scene, source), deeper(source)])] : [];
  const last = made.get(id);
  let placement: Placement;
  if (last && last.transform === transform && last.offset === offset && last.parent === parent
    && last.sources.length === sources.length && last.sources.every((source, index) => source === sources[index])) {
    placement = last.placement;
  } else {
    const local = transformMatrix(transform);
    const own = parent ? parent.clone().multiply(local) : local;
    const world = motion ? controlledWorld(node as ObjectNode, own, (other) => nodeById(scene, other), deeper) : own;
    placement = { world, geometry: offset ? world.clone().multiply(transformMatrix(offset)) : world };
    made.set(id, { transform, offset, parent, sources, placement });
  }
  map.set(id, placement);
  return placement;
}

/** Where a node's pivot stands: pivot to world. */
export const worldMatrix = (scene: Pick<Scene, "nodes">, id: string): Matrix4 => placementOf(scene, id).world;
/** Where a node's geometry stands: geometry to world, the pivot offset included. */
export const geometryMatrix = (scene: Pick<Scene, "nodes">, id: string): Matrix4 => placementOf(scene, id).geometry;

/** Where the parent of a node stands, or undefined for one that hangs from nothing. */
export function parentMatrix(scene: Pick<Scene, "nodes">, node: SceneNode): Matrix4 | undefined {
  const parent = parentOf(node);
  return parent !== undefined && nodeById(scene, parent) ? worldMatrix(scene, parent) : undefined;
}

const worldNodes = new WeakMap<ObjectNode, { world: Matrix4; target: Matrix4 | undefined; node: ObjectNode }>();
const TARGET_DISTANCE = CAMERA_PARAMS.find((spec) => spec.key === "target_distance")!;

/**
 * The object with its transform as it stands in the world (its turn and scale, without any shear), for placing
 * lights, cameras and icons; a camera that looks at a target sees it at its target distance. An object that hangs
 * from nothing and has no controllers is itself. Never write the result back.
 */
export function inWorld<N extends ObjectNode>(scene: Pick<Scene, "nodes">, node: N): N {
  if (parentMatrix(scene, node) === undefined && !node.motion) return node;
  const world = worldMatrix(scene, node.id);
  const look = node.type === "camera" ? node.motion?.rotation?.node : undefined;
  const target = look !== undefined && nodeById(scene, look) ? worldMatrix(scene, look) : undefined;
  const cached = worldNodes.get(node);
  if (cached?.world === world && cached.target === target) return cached.node as N;
  const distance = target && new Vector3().setFromMatrixPosition(target).distanceTo(new Vector3().setFromMatrixPosition(world));
  const placed = {
    ...node, transform: matrixTransform(world, node.transform.rotation),
    ...(distance && "params" in node ? { params: { ...node.params, target_distance: fitParam(TARGET_DISTANCE, distance) } } : {}),
  } as N;
  worldNodes.set(node, { world, target, node: placed });
  return placed;
}

/** The transform that puts a node at `world` (pivot to world) under its parent, as a scene file accepts it. */
export function localTransform(scene: Pick<Scene, "nodes">, node: ObjectNode, world: Matrix4): Transform {
  const parent = parentMatrix(scene, node);
  return matrixTransform(parent ? parent.clone().invert().multiply(world) : world, node.transform.rotation);
}
