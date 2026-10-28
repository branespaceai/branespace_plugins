/**
 * Giving objects controllers and taking them away, and what deleting and cloning do with them. A Path controller
 * starts with % Along Path keyed 0 at the start of the active time segment and 100 at its end, as the classic
 * controller did; Look At starts upright with no roll, a light or camera looking with its -Z. Picking another
 * path or target keeps the controller's parameters and keys. Taking a controller away leaves the object where it
 * stood at the frame shown, a camera keeping the distance to its target as its Target Distance. A target goes
 * with the lights and cameras that look at it: deleting either takes both, and cloning a light or camera clones
 * its target. Deleting what any other controller places by takes that controller away, the object staying put.
 */
import { Matrix4, Vector3 } from "three";
import { MOTION_PARAMS, MOTION_SLOTS, setKey, type Controller, type Motion, type MotionSlot, type NodeAnimation } from "../document/animation";
import { CAMERA_PARAMS } from "../document/lights";
import { isObject, type ObjectNode, type SceneNode } from "../document/nodes";
import type { Scene } from "../document/scene";
import { defaults, fitParam, type ParamValue } from "../geometry/objects/params";
import { dependsOn, localTransform, nodeById, worldMatrix } from "./links";
import { pathOf } from "./motion";

const VERBS: Readonly<Record<MotionSlot, string>> = { position: "follow", rotation: "look at" };

/** Why `source` cannot place `id` through the controller in `slot`, or undefined when it can. */
export function controllerRefusal(scene: Scene, id: string, slot: MotionSlot, source: string): string | undefined {
  const node = nodeById(scene, id), other = nodeById(scene, source);
  if (!node || !other || !isObject(node) || !isObject(other)) return "That object is not in the scene.";
  if (id === source) return `${node.name} cannot ${VERBS[slot]} itself.`;
  if (slot === "position" && !pathOf(other)) return `${other.name} is not a shape, or its modifiers have made a mesh of it.`;
  if (dependsOn(scene, source, id)) return `${other.name} stands by ${node.name}, through its links or controllers, so ${node.name} cannot ${VERBS[slot]} it.`;
  return undefined;
}

const update = (scene: Scene, id: string, change: (node: ObjectNode) => ObjectNode): Scene => {
  let changed = false;
  const nodes = scene.nodes.map((node) => {
    if (node.id !== id || !isObject(node)) return node;
    const next = change(node);
    if (next !== node) changed = true;
    return next;
  });
  return changed ? { ...scene, nodes } : scene;
};

/**
 * `id` placed by `source` through the controller in `slot`: a new controller with its classic start, or the one
 * it has pointed at `source`. The caller checks `controllerRefusal` first.
 */
export function setController(scene: Scene, id: string, slot: MotionSlot, source: string): Scene {
  return update(scene, id, (node) => {
    const current = node.motion?.[slot];
    if (current) return current.node === source ? node : { ...node, motion: { ...node.motion, [slot]: { ...current, node: source } } };
    const looks = slot === "rotation" && (node.type === "light" || node.type === "camera");
    const controller: Controller = { node: source, params: { ...defaults(MOTION_PARAMS[slot]), ...(looks ? { axis: "z", flip: true } : {}) }, extraParams: {}, extra: {} };
    const motion: Motion = { ...node.motion, [slot]: controller };
    if (slot !== "position") return { ...node, motion };
    const { start, end } = scene.time;
    const percent = setKey(setKey(undefined, start, 0), end, 100);
    const animation: NodeAnimation = { ...node.animation, motion: { ...node.animation?.motion, position: { percent } } };
    return { ...node, motion, animation };
  });
}

/** One parameter of the controller in `slot` changed. */
export function setControllerParam(scene: Scene, id: string, slot: MotionSlot, key: string, value: ParamValue): Scene {
  return update(scene, id, (node) => {
    const controller = node.motion?.[slot];
    if (!controller || controller.params[key] === value) return node;
    return { ...node, motion: { ...node.motion, [slot]: { ...controller, params: { ...controller.params, [key]: value } } } };
  });
}

/** Where the objects among `ids` stand now, and each camera's distance to what it looks at, for taking controllers away. */
function standings(scene: Scene, ids: Iterable<string>): Map<string, { world: Matrix4; distance?: number }> {
  const out = new Map<string, { world: Matrix4; distance?: number }>();
  for (const id of ids) {
    const node = nodeById(scene, id);
    if (!node || !isObject(node)) continue;
    const world = worldMatrix(scene, id);
    const look = node.type === "camera" ? node.motion?.rotation?.node : undefined;
    const target = look === undefined ? undefined : nodeById(scene, look);
    const distance = target ? new Vector3().setFromMatrixPosition(worldMatrix(scene, target.id)).distanceTo(new Vector3().setFromMatrixPosition(world)) : undefined;
    out.set(id, { world, ...(distance ? { distance } : {}) });
  }
  return out;
}

const TARGET_DISTANCE = CAMERA_PARAMS.find((spec) => spec.key === "target_distance")!;

/** The node without the controllers in `slots` and their keys, standing at `world` under its parent. */
function released(scene: Scene, node: ObjectNode, slots: ReadonlySet<MotionSlot>, standing: { world: Matrix4; distance?: number }): ObjectNode {
  const motion = Object.fromEntries(MOTION_SLOTS.flatMap((slot) => (node.motion?.[slot] && !slots.has(slot) ? [[slot, node.motion[slot]]] : [])));
  const keys = Object.fromEntries(MOTION_SLOTS.flatMap((slot) => (node.animation?.motion?.[slot] && !slots.has(slot) ? [[slot, node.animation.motion[slot]]] : [])));
  const { motion: _, animation: __, ...rest } = node;
  const { motion: ___, ...animation } = node.animation ?? {};
  const kept: NodeAnimation = { ...animation, ...(Object.keys(keys).length ? { motion: keys } : {}) };
  const out = {
    ...rest, transform: localTransform(scene, node, standing.world),
    ...(Object.keys(motion).length ? { motion } : {}), ...(Object.keys(kept).length ? { animation: kept } : {}),
  } as ObjectNode;
  return out.type === "camera" && slots.has("rotation") && standing.distance
    ? { ...out, params: { ...out.params, target_distance: fitParam(TARGET_DISTANCE, standing.distance) } } : out;
}

/** `id` without the controller in `slot`, where it stood. */
export function removeController(scene: Scene, id: string, slot: MotionSlot): Scene {
  const node = nodeById(scene, id);
  if (!node || !isObject(node) || !node.motion?.[slot]) return scene;
  const standing = standings(scene, [id]).get(id)!;
  return update(scene, id, (own) => released(scene, own, new Set([slot]), standing));
}

const isTargetOf = (scene: Scene, node: SceneNode): string | undefined => {
  const look = node.type === "light" || node.type === "camera" ? node.motion?.rotation?.node : undefined;
  return look !== undefined && nodeById(scene, look)?.type === "target" ? look : undefined;
};

/** `ids` with the targets the lights and cameras among them look at, and the lights and cameras that look at the targets among them. */
export function withTargets(scene: Scene, ids: ReadonlySet<string>): Set<string> {
  const out = new Set(ids);
  for (const node of scene.nodes) {
    const target = isTargetOf(scene, node);
    if (target === undefined) continue;
    if (ids.has(node.id)) out.add(target);
    if (ids.has(target)) out.add(node.id);
  }
  return out;
}

/** The targets of the lights and cameras among `ids`, not among them yet: cloning those clones these too. */
export function targetsOf(scene: Scene, ids: readonly string[]): string[] {
  const chosen = new Set(ids);
  return scene.nodes.flatMap((node) => {
    const target = chosen.has(node.id) ? isTargetOf(scene, node) : undefined;
    return target !== undefined && !chosen.has(target) ? [target] : [];
  });
}

/**
 * The work of deleting `gone` for the controllers left behind: worked out from the scene before the deletion,
 * then applied to the scene after it, it takes away each controller whose object went, leaving its object
 * where it stood.
 */
export function releaseFor(scene: Scene, gone: ReadonlySet<string>): (after: Scene) => Scene {
  const slots = new Map<string, Set<MotionSlot>>();
  for (const node of scene.nodes) {
    if (!isObject(node) || gone.has(node.id) || !node.motion) continue;
    const lost = MOTION_SLOTS.filter((slot) => node.motion![slot] && gone.has(node.motion![slot]!.node));
    if (lost.length) slots.set(node.id, new Set(lost));
  }
  if (slots.size === 0) return (after) => after;
  const where = standings(scene, slots.keys());
  return (after) => ({
    ...after, nodes: after.nodes.map((node) => (isObject(node) && slots.has(node.id) ? released(after, node, slots.get(node.id)!, where.get(node.id)!) : node)),
  });
}
