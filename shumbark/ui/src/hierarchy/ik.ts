/**
 * IK for chains of rigid parts, as the classic modeller's interactive and applied IK turned them. A chain runs from
 * an object up through its parents to the first terminator (or to the top), and its joints turn, about their active
 * axes and within their limits, so that the object at its end reaches a goal; nothing stretches. The solver is
 * cyclic coordinate descent: from the end's parent up, each joint turns its part of the chain towards the goal,
 * pass after pass, until the end is there or no longer gets closer. Applying IK keys every joint of the chain at
 * each frame of a range, the end reaching for the object it follows as that stands at the frame.
 */
import { Matrix4, Quaternion, Vector3 } from "three";
import { sceneAt, setKey } from "../document/animation";
import { DEFAULT_IK, isObject, tidy, type IkSettings, type JointAxis, type ObjectNode, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { nearestDegrees, rotationQuaternion, transformMatrix } from "../document/transforms";
import { MAX_LINK_DEPTH, nodeById, parentMatrix, parentOf, worldMatrix } from "./links";

export const ikOf = (node: ObjectNode): IkSettings => node.ik ?? DEFAULT_IK;

/** The joints IK turns for `id`: its parent and on up to the first terminator, or to the top; the nearest first. */
export function ikChain(scene: Scene, id: string): string[] {
  const out: string[] = [];
  const node = nodeById(scene, id);
  let parent = node && parentOf(node);
  while (parent !== undefined && out.length < MAX_LINK_DEPTH) {
    const joint = nodeById(scene, parent);
    if (!joint || !isObject(joint)) break;
    out.push(parent);
    if (ikOf(joint).terminator) break;
    parent = parentOf(joint);
  }
  return out;
}

/** A joint's turn kept to its active axes (the others as they were) and, where limited, within its limits. */
function constrained(next: Vec3, was: Vec3, joints: readonly [JointAxis, JointAxis, JointAxis]): Vec3 {
  return next.map((angle, axis) => {
    const joint = joints[axis]!;
    if (!joint.active) return was[axis]!;
    return joint.limited ? Math.min(joint.to, Math.max(joint.from, angle)) : angle;
  }) as unknown as Vec3;
}

export const IK_PASSES = 40;
const CLOSE = 1e-6;

/** The scene with the chain that `id` ends turned so `id`'s pivot reaches `goal` (in world space), or as near as its joints allow. */
export function solveIk(scene: Scene, id: string, goal: Vec3): Scene {
  const end = nodeById(scene, id);
  const chain = ikChain(scene, id);
  if (!end || !isObject(end) || chain.length === 0) return scene;
  // The top of the chain first; above it, the world stays as it is.
  const joints = chain.reverse().map((jointId) => {
    const node = nodeById(scene, jointId) as ObjectNode;
    return { node, rotation: node.transform.rotation, joints: ikOf(node).joints };
  });
  const above = parentMatrix(scene, joints[0]!.node) ?? new Matrix4();
  const tip = transformMatrix(end.transform);
  const target = new Vector3(...goal);
  const worlds = () => {
    let world = above;
    return joints.map((joint) => (world = world.clone().multiply(transformMatrix({ ...joint.node.transform, rotation: joint.rotation }))));
  };
  const reach = (placed: readonly Matrix4[]) => new Vector3().setFromMatrixPosition(placed.at(-1)!.clone().multiply(tip));
  let best = reach(worlds()).distanceTo(target);
  for (let pass = 0; pass < IK_PASSES && best > CLOSE; pass += 1) {
    for (let index = joints.length - 1; index >= 0; index -= 1) {
      const placed = worlds();
      const pivot = new Vector3().setFromMatrixPosition(placed[index]!);
      const from = reach(placed).sub(pivot), to = target.clone().sub(pivot);
      if (from.lengthSq() < 1e-18 || to.lengthSq() < 1e-18) continue;
      // The turn in the world that swings the end towards the goal, carried into the joint's parent's space.
      const turn = new Quaternion().setFromUnitVectors(from.normalize(), to.normalize());
      const parentTurn = new Quaternion();
      (index === 0 ? above : placed[index - 1]!).decompose(new Vector3(), parentTurn, new Vector3());
      const local = parentTurn.clone().invert().multiply(turn).multiply(parentTurn).multiply(rotationQuaternion(joints[index]!.rotation));
      const joint = joints[index]!;
      joint.rotation = constrained(nearestDegrees(local, joint.rotation), joint.rotation, joint.joints);
    }
    const now = reach(worlds()).distanceTo(target);
    if (now > best - CLOSE * 1e-3) { best = Math.min(best, now); break; }
    best = now;
  }
  const turned = new Map(joints.map((joint) => [joint.node.id, joint.rotation.map(tidy) as unknown as Vec3]));
  return {
    ...scene, nodes: scene.nodes.map((node) => {
      const rotation = turned.get(node.id);
      return rotation && isObject(node) && rotation.some((angle, axis) => angle !== node.transform.rotation[axis]) ? { ...node, transform: { ...node.transform, rotation } } : node;
    }),
  };
}

/** An object's IK settings changed. */
export function setIk(scene: Scene, id: string, change: (ik: IkSettings) => IkSettings): Scene {
  return { ...scene, nodes: scene.nodes.map((node) => (node.id === id && isObject(node) ? { ...node, ik: change(ikOf(node)) } : node)) };
}

/**
 * Apply IK: the chain `id` ends keyed at every frame from `start` to `end`, each frame's turn reaching for what `id`
 * follows as it stands then; undefined when `id` follows nothing that is there.
 */
export function applyIk(scene: Scene, id: string, start: number, end: number): Scene | undefined {
  const node = nodeById(scene, id);
  const follow = node && isObject(node) ? ikOf(node).follow : undefined;
  if (follow === undefined || !nodeById(scene, follow) || ikChain(scene, id).length === 0) return undefined;
  let current = scene;
  for (let frame = Math.min(start, end); frame <= Math.max(start, end); frame += 1) {
    const shown = sceneAt(current, frame);
    const goal = new Vector3().setFromMatrixPosition(worldMatrix(shown, follow)).toArray() as unknown as Vec3;
    const solved = solveIk(shown, id, goal);
    const chain = new Set(ikChain(shown, id));
    current = {
      ...current, nodes: current.nodes.map((own) => {
        if (!chain.has(own.id) || !isObject(own)) return own;
        const rotation = (nodeById(solved, own.id) as ObjectNode).transform.rotation;
        return { ...own, animation: { ...own.animation, rotation: setKey(own.animation?.rotation, frame, rotation) } };
      }),
    };
  }
  return current;
}
