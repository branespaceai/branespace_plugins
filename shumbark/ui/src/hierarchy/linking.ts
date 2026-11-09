/**
 * Linking and unlinking. An object keeps standing where it stands when it gets a new parent, or none: its
 * transform and every key of its position, rotation and scale are carried into the new parent's space as the
 * parents stand at this frame. While the parents keep still, the keys then move it exactly as before; a
 * rotation key keeps the turn it adds to the key before it, so a spin stays a spin.
 */
import { Matrix3, Matrix4, Quaternion, Vector3 } from "three";
import type { Key, NodeAnimation, Track } from "../document/animation";
import { foreignTransform } from "../document/nodeJson";
import { fileCoordinate, fileScale, tidy, type ForeignNode, type ObjectNode, type SceneNode, type Transform, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { matrixTransform, nearestDegrees, rotationQuaternion, transformMatrix } from "../document/transforms";
import { ancestorsOf, childrenOf, dependsOn, heightOf, isWithin, MAX_LINK_DEPTH, nodeById, parentMatrix, parentOf, worldMatrix } from "./links";

const isIdentity = (matrix: Matrix4) => matrix.elements.every((value, index) => Math.abs(value - (index % 5 === 0 ? 1 : 0)) < 1e-12);

/**
 * The object with its transform and transform keys carried through `change`, a matrix from its parent's space
 * to another; exact while `change` neither shears nor scales unevenly, which is all a scene's parents do unless
 * one of them is scaled unevenly.
 */
export function rebase<N extends ObjectNode>(node: N, change: Matrix4): N {
  if (isIdentity(change)) return node;
  const position = new Vector3(), turn = new Quaternion(), size = new Vector3();
  change.decompose(position, turn, size);
  // A mirroring change (three.js gives it a negative X scale) mirrors each turn through the YZ plane first.
  const mirrored = change.determinant() < 0;
  const linear = new Matrix3().setFromMatrix4(change);
  const point = (value: Vec3): Vec3 => {
    const moved = new Vector3(...value).applyMatrix4(change);
    return [fileCoordinate(moved.x), fileCoordinate(moved.y), fileCoordinate(moved.z)];
  };
  const turned = (value: Vec3, near: Vec3): Vec3 => {
    const own = rotationQuaternion(value);
    if (mirrored) own.set(own.x, -own.y, -own.z, own.w);
    return nearestDegrees(turn.clone().multiply(own), near);
  };
  const grown = (value: Vec3): Vec3 => [tidy(fileScale(value[0] * size.x)), tidy(fileScale(value[1] * size.y)), tidy(fileScale(value[2] * size.z))];
  const transform: Transform = { position: point(node.transform.position), rotation: turned(node.transform.rotation, node.transform.rotation), scale: grown(node.transform.scale) };
  const animation = node.animation && rebaseKeys(node.animation, {
    point, grown, turned, slope: (slope) => new Vector3(...slope).applyMatrix3(linear).toArray(), growth: (slope) => slope.map((value, axis) => value * size.getComponent(axis)),
  });
  return { ...node, transform, ...(animation ? { animation } : {}) };
}

interface Changes {
  point(value: Vec3): Vec3;
  grown(value: Vec3): Vec3;
  turned(value: Vec3, near: Vec3): Vec3;
  /** A position key's slope, and a scale key's. */
  slope(slope: readonly number[]): number[];
  growth(slope: readonly number[]): number[];
}

function rebaseKeys(animation: NodeAnimation, changes: Changes): NodeAnimation {
  const each = (track: Track<Vec3> | undefined, value: (key: Key<Vec3>) => Vec3, slope?: (slope: readonly number[]) => number[]) => track?.map((key): Key<Vec3> => ({
    ...key, value: value(key),
    ...(slope && key.inSlope ? { inSlope: slope(key.inSlope) } : {}), ...(slope && key.outSlope ? { outSlope: slope(key.outSlope) } : {}),
  }));
  // Each rotation key lands as near the one before it as the turn it adds allows.
  let previous: { from: Vec3; to: Vec3 } | undefined;
  const rotation = each(animation.rotation, (key) => {
    const near: Vec3 = previous ? previous.to.map((angle, axis) => angle + key.value[axis]! - previous!.from[axis]!) as unknown as Vec3 : key.value;
    const to = changes.turned(key.value, near);
    previous = { from: key.value, to };
    return to;
  });
  const position = each(animation.position, (key) => changes.point(key.value), changes.slope);
  const scale = each(animation.scale, (key) => changes.grown(key.value), changes.growth);
  return { ...animation, ...(position ? { position } : {}), ...(rotation ? { rotation } : {}), ...(scale ? { scale } : {}) };
}

const withParent = <N extends ObjectNode>(node: N, parent: string | undefined): N => {
  if (parent !== undefined) return { ...node, parent };
  const { parent: _, ...rest } = node;
  return rest as N;
};

/** An object from a newer release under another parent, where it stands, its raw fields otherwise as they were. */
function foreignMoved(node: ForeignNode, change: Matrix4, parent: string | undefined): ForeignNode {
  const { parent: _, ...raw } = node.raw;
  const standing = transformMatrix(foreignTransform(node));
  return { ...node, raw: { ...raw, ...(parent === undefined ? {} : { parent }), transform: matrixTransform(change.clone().multiply(standing), foreignTransform(node).rotation) } };
}

/**
 * Gives each object in `moves` its new parent (undefined for none), each kept where it stands. Every change is
 * worked out from the scene as given, so objects can change parents together. A group left without members goes.
 */
export function relink(scene: Scene, moves: ReadonlyMap<string, string | undefined>): Scene {
  if (moves.size === 0) return scene;
  const left = new Set<string>();
  const nodes = scene.nodes.map((node): SceneNode => {
    if (!moves.has(node.id)) return node;
    const parent = moves.get(node.id), was = parentOf(node);
    if (parent === was) return node;
    if (was !== undefined) left.add(was);
    const before = parentMatrix(scene, node);
    const after = parent === undefined ? undefined : worldMatrix(scene, parent);
    const change = after ? after.clone().invert() : new Matrix4();
    if (before) change.multiply(before);
    return node.type === "foreign" ? foreignMoved(node, change, parent) : withParent(rebase(node, change), parent);
  });
  return nodes.every((node, index) => node === scene.nodes[index]) ? scene : dropEmptyGroups({ ...scene, nodes }, left);
}

/** Drops the group heads among `heads` that nothing hangs from any more, and so on upwards: a group without members goes. */
export function dropEmptyGroups(scene: Scene, heads: Iterable<string>): Scene {
  const gone = new Set<string>();
  const waiting = [...heads];
  while (waiting.length > 0) {
    const id = waiting.pop()!;
    const node = nodeById(scene, id);
    if (gone.has(id) || node?.type !== "group" || childrenOf(scene, id).some((child) => !gone.has(child))) continue;
    gone.add(id);
    const parent = parentOf(node);
    if (parent !== undefined) waiting.push(parent);
  }
  return gone.size ? { ...scene, nodes: scene.nodes.filter((node) => !gone.has(node.id)) } : scene;
}

/** What linking `id` to `parent` would break, or undefined when it may: a loop (through controllers too), or links nested too deeply. */
function linkRefusal(scene: Scene, id: string, parent: string): string | undefined {
  const node = nodeById(scene, id), target = nodeById(scene, parent);
  if (!node || !target) return "That object is not in the scene.";
  if (isWithin(scene, parent, id)) return parent === id ? `${node.name} cannot hang from itself.` : `${node.name} cannot hang from ${target.name}, which hangs from it.`;
  if (dependsOn(scene, parent, id)) return `${node.name} cannot hang from ${target.name}, which follows or looks at it.`;
  if (ancestorsOf(scene, parent).length + 1 + heightOf(scene, id) >= MAX_LINK_DEPTH) return `Links nest at most ${MAX_LINK_DEPTH} deep.`;
  return undefined;
}

/** Links the objects among `ids` to `parent`, or unlinks them with none; `refused` says why any could not be linked. */
export function linkNodes(scene: Scene, ids: readonly string[], parent: string | undefined): { scene: Scene; linked: string[]; refused: string[] } {
  const moves = new Map<string, string | undefined>();
  const refused: string[] = [];
  for (const id of ids) {
    const node = nodeById(scene, id);
    if (!node || node.type === "foreign" || parentOf(node) === parent) continue;
    const refusal = parent === undefined ? undefined : linkRefusal(scene, id, parent);
    if (refusal) refused.push(refusal); else moves.set(id, parent);
  }
  return { scene: relink(scene, moves), linked: [...moves.keys()], refused };
}
