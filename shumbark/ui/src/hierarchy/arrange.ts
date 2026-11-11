/**
 * The Tools menu's edits, as the classic tools made them: Mirror, Array, Align, Snapshot and the Spacing Tool.
 * Each moves objects (and what hangs from them) through the world, their keys with them, and most make clones
 * first: copies, instances or references (see cloneNodes). Mirror flips through the transform centre; Array
 * steps each copy by its increments about the centre, in up to three dimensions; Align lines objects up with a
 * target by their bounds or pivots, turns them as it is turned and scales them as it is; Snapshot leaves still
 * copies where objects stood at frames; the Spacing Tool stands copies evenly along a path's length.
 */
import { Matrix4, Quaternion, Vector3 } from "three";
import { sceneAt } from "../document/animation";
import { cloneNodes, type CloneMode } from "../document/edits";
import { collapseNodes } from "../document/editmesh";
import { fileCoordinate, isObject, type ObjectNode, type SceneNode, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { matrixTransform, rotationDegrees, rotationQuaternion } from "../document/transforms";
import type { Bounds } from "../geometry/mesh/polymesh";
import { frameAt, pointAt } from "../geometry/shapes/paths";
import { rebase } from "./linking";
import { geometryMatrix, nodeById, parentMatrix, topLevel, worldMatrix } from "./links";
import { pathFraction, pathOf } from "./motion";

/** The most copies one Array, Snapshot or Spacing Tool makes. */
export const MAX_COPIES = 2000;

/** The objects among `ids` that move by themselves, moved by `change`, a matrix in world space; what hangs from them follows. */
export function changeNodes(scene: Scene, ids: readonly string[], change: Matrix4): Scene {
  const tops = new Set(topLevel(scene, ids));
  return {
    ...scene, nodes: scene.nodes.map((node): SceneNode => {
      if (!isObject(node) || !tops.has(node.id)) return node;
      const parent = parentMatrix(scene, node);
      return rebase(node, parent ? parent.clone().invert().multiply(change).multiply(parent) : change);
    }),
  };
}

const about = (center: Vec3, change: Matrix4) =>
  new Matrix4().makeTranslation(...center).multiply(change).multiply(new Matrix4().makeTranslation(-center[0], -center[1], -center[2]));

/** Clones made with `mode`, or with none the objects themselves. */
const cloned = (scene: Scene, ids: readonly string[], mode: CloneMode | undefined) => (mode ? cloneNodes(scene, ids, mode) : { scene, ids: [...ids] });

export type MirrorAxis = "x" | "y" | "z" | "xy" | "yz" | "zx";

/** Mirror: through `center` along `axis` (each axis of a plane), then `offset` further along it. */
export function mirrorNodes(scene: Scene, ids: readonly string[], axis: MirrorAxis, center: Vec3, offset: number, mode?: CloneMode): { scene: Scene; ids: string[] } {
  const flip = [axis.includes("x"), axis.includes("y"), axis.includes("z")];
  const change = new Matrix4().makeTranslation(...(flip.map((on) => (on ? offset : 0)) as unknown as Vec3))
    .multiply(about(center, new Matrix4().makeScale(...(flip.map((on) => (on ? -1 : 1)) as unknown as Vec3))));
  const made = cloned(scene, ids, mode);
  return { scene: changeNodes(made.scene, made.ids, change), ids: made.ids };
}

export interface ArraySpec {
  /** Each copy's move, turn (degrees about the world X, then Y, then Z) and scale (per cent) from the one before it. */
  readonly move: Vec3;
  readonly rotate: Vec3;
  readonly scale: Vec3;
  /** How many there are along each dimension, the originals among them; 1 leaves a dimension out. */
  readonly counts: readonly [number, number, number];
  /** How far apart the rows of the second and third dimensions stand. */
  readonly rows: readonly [Vec3, Vec3];
}

export const arrayTotal = (spec: ArraySpec) => spec.counts[0] * spec.counts[1] * spec.counts[2];

/** Array: the copies the spec makes, the originals standing first in each dimension. */
export function arrayNodes(scene: Scene, ids: readonly string[], spec: ArraySpec, center: Vec3, mode: CloneMode): { scene: Scene; ids: string[] } {
  if (arrayTotal(spec) > MAX_COPIES + 1) return { scene, ids: [] };
  let current = scene;
  const made: string[] = [];
  const [c1, c2, c3] = spec.counts;
  for (let k = 0; k < c3; k += 1) {
    for (let j = 0; j < c2; j += 1) {
      for (let i = 0; i < c1; i += 1) {
        if (i === 0 && j === 0 && k === 0) continue;
        const at = (axis: number) => spec.move[axis]! * i + spec.rows[0][axis]! * j + spec.rows[1][axis]! * k;
        const turn = rotationQuaternion(spec.rotate.map((angle) => angle * i) as unknown as Vec3);
        const size = new Vector3(...spec.scale.map((percent) => (percent / 100) ** i));
        const change = new Matrix4().makeTranslation(at(0), at(1), at(2)).multiply(about(center, new Matrix4().compose(new Vector3(), turn, size)));
        const copies = cloneNodes(current, ids, mode);
        current = changeNodes(copies.scene, copies.ids, change);
        made.push(...copies.ids);
      }
    }
  }
  return { scene: current, ids: made };
}

export type AlignPoint = "min" | "center" | "pivot" | "max";
export interface AlignSpec {
  /** The world axes to line up on, and which point of each object meets which point of the target. */
  readonly position: readonly [boolean, boolean, boolean];
  readonly current: AlignPoint;
  readonly target: AlignPoint;
  /** The world turns (about X, Y, Z) and the scale factors to take from the target. */
  readonly orientation: readonly [boolean, boolean, boolean];
  readonly scale: readonly [boolean, boolean, boolean];
}

/** An object's bounds as it stands in a scene, for Align. */
export type Measure = (scene: Scene, id: string) => Bounds | undefined;

/** Align: each object among `ids` (and what hangs from it) lined up with `target`, after taking its turn and scale. */
export function alignNodes(scene: Scene, ids: readonly string[], target: string, spec: AlignSpec, measure: Measure): Scene {
  const other = nodeById(scene, target);
  if (!other || !isObject(other)) return scene;
  const pivotOf = (from: Scene, id: string) => new Vector3().setFromMatrixPosition(worldMatrix(from, id));
  const pointOf = (from: Scene, id: string, which: AlignPoint): Vector3 => {
    const bounds = which === "pivot" ? undefined : measure(from, id);
    if (!bounds) return pivotOf(from, id);
    const pick = (axis: 0 | 1 | 2) => (which === "min" ? bounds.min[axis] : which === "max" ? bounds.max[axis] : (bounds.min[axis] + bounds.max[axis]) / 2);
    return new Vector3(pick(0), pick(1), pick(2));
  };
  const turned = new Quaternion(), ignored = new Vector3();
  worldMatrix(scene, target).decompose(ignored, turned, new Vector3());
  const goal = rotationDegrees(turned);
  let current = scene;
  for (const id of topLevel(scene, ids).filter((item) => item !== target)) {
    const node = nodeById(current, id) as ObjectNode;
    if (spec.scale.some(Boolean)) {
      // The target's scale as it shows in the world, whatever either hangs from.
      const sizeOf = (id: string) => { const size = new Vector3(); worldMatrix(current, id).decompose(new Vector3(), new Quaternion(), size); return size; };
      const own = sizeOf(id), goal = sizeOf(target);
      const scale = node.transform.scale.map((value, axis) => (spec.scale[axis] ? value * (goal.getComponent(axis) / own.getComponent(axis)) : value)) as unknown as Vec3;
      current = { ...current, nodes: current.nodes.map((item) => (item.id === id ? { ...node, transform: { ...node.transform, scale } } : item)) };
    }
    if (spec.orientation.some(Boolean)) {
      const own = new Quaternion();
      worldMatrix(current, id).decompose(ignored, own, new Vector3());
      const angles = rotationDegrees(own).map((angle, axis) => (spec.orientation[axis] ? goal[axis]! : angle)) as unknown as Vec3;
      const change = new Matrix4().makeRotationFromQuaternion(rotationQuaternion(angles).multiply(own.invert()));
      current = changeNodes(current, [id], about(pivotOf(current, id).toArray() as unknown as Vec3, change));
    }
    if (spec.position.some(Boolean)) {
      const from = pointOf(current, id, spec.current), to = pointOf(current, target, spec.target);
      const shift = [0, 1, 2].map((axis) => (spec.position[axis] ? to.getComponent(axis) - from.getComponent(axis) : 0)) as unknown as Vec3;
      current = changeNodes(current, [id], new Matrix4().makeTranslation(...shift));
    }
  }
  return current;
}

/** The frames a Snapshot takes: the one shown, or `copies` evenly from `from` to `to`. */
export function snapshotFrames(from: number, to: number, copies: number): number[] {
  const count = Math.max(1, Math.min(MAX_COPIES, Math.round(copies)));
  return count === 1 ? [from] : Array.from({ length: count }, (_, index) => Math.round(from + ((to - from) * index) / (count - 1)));
}

/**
 * Snapshot: still copies of the objects among `ids` where they stood, as they stood, at each of `frames`, without
 * keys or controllers; a copy hangs from its parent's copy when that was taken too, else it stands in the world.
 * Mesh collapses each into an editable mesh of what it looked like then.
 */
export function snapshotNodes(stored: Scene, ids: readonly string[], frames: readonly number[], mode: CloneMode | "mesh"): { scene: Scene; ids: string[] } {
  let current = stored;
  const made: string[] = [];
  for (const frame of frames) {
    const shown = sceneAt(stored, frame);
    const atFrame = new Map(shown.nodes.map((node) => [node.id, node]));
    // Cloned from the objects as they stood then, among the copies made so far, so ids stay fresh; particle systems
    // are baked as they stood then too.
    const base: Scene = { ...current, ...(shown.now === undefined ? {} : { now: shown.now }), nodes: current.nodes.map((node) => atFrame.get(node.id) ?? node) };
    const copies = cloneNodes(base, ids, mode === "mesh" ? "copy" : mode);
    const originalOf = new Map(copies.ids.map((id, index) => [id, copies.originals[index]!]));
    let still: Scene = {
      ...copies.scene, nodes: copies.scene.nodes.map((node) => {
        const original = originalOf.get(node.id);
        if (original === undefined || !isObject(node)) return node;
        const { animation: _, motion: __, parent, ...rest } = node;
        return (parent !== undefined && originalOf.has(parent) ? { ...rest, parent }
          : { ...rest, transform: matrixTransform(worldMatrix(shown, original), node.transform.rotation) }) as ObjectNode;
      }),
    };
    if (mode === "mesh") still = collapseNodes(still, copies.ids, true);
    const fresh = new Set(copies.ids);
    // The originals keep their keys; an instance's original joins the group its copies started.
    current = {
      ...current, nodes: [
        ...current.nodes.map((node) => {
          const joined = still.nodes.find((item) => item.id === node.id);
          return joined && isObject(joined) && isObject(node) && "instance" in joined && !("instance" in node) ? { ...node, instance: joined.instance } as ObjectNode : node;
        }),
        ...still.nodes.filter((node) => fresh.has(node.id)),
      ],
    };
    made.push(...copies.ids);
  }
  return { scene: current, ids: made };
}

/**
 * The Spacing Tool: `count` clones of the objects among `ids` stood evenly along `path`'s length (from end to end
 * of an open path, round a closed one), the first object's pivot on the path; with Follow each turns along it.
 */
export function spaceNodes(scene: Scene, ids: readonly string[], path: string, count: number, follow: boolean, mode: CloneMode): { scene: Scene; ids: string[] } {
  const line = pathOf(nodeById(scene, path));
  const tops = topLevel(scene, ids);
  if (!line || tops.length === 0 || count < 1 || count > MAX_COPIES) return { scene, ids: [] };
  const onPath = geometryMatrix(scene, path);
  const pivot = new Vector3(), turn = new Quaternion();
  worldMatrix(scene, tops[0]!).decompose(pivot, turn, new Vector3());
  let current = scene;
  const made: string[] = [];
  for (let index = 0; index < count; index += 1) {
    const fraction = line.closed ? index / count : count === 1 ? 0.5 : index / (count - 1);
    const point = new Vector3(...pointAt(line, pathFraction(line, fraction * 100), true)).applyMatrix4(onPath);
    let change = new Matrix4().makeTranslation(point.x - pivot.x, point.y - pivot.y, point.z - pivot.z);
    if (follow) {
      const frame = frameAt(line, fraction, true);
      const x = new Vector3(...frame.tangent).transformDirection(onPath), z = new Vector3(...frame.binormal).transformDirection(onPath);
      const y = z.clone().cross(x).normalize();
      const along = new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(x, y.clone(), x.clone().cross(y)));
      change = new Matrix4().makeTranslation(point.x, point.y, point.z).multiply(new Matrix4().makeRotationFromQuaternion(along.multiply(turn.clone().invert())))
        .multiply(new Matrix4().makeTranslation(-pivot.x, -pivot.y, -pivot.z));
    }
    const copies = cloneNodes(current, ids, mode);
    current = changeNodes(copies.scene, copies.ids, change);
    made.push(...copies.ids);
  }
  return { scene: current, ids: made };
}

/** The transform centre of a selection: the middle of its bounds for several objects, else the one's pivot. */
export function transformCenter(scene: Scene, units: readonly string[], bounds: Bounds | undefined): Vec3 {
  if (units.length > 1 && bounds) return [0, 1, 2].map((axis) => fileCoordinate((bounds.min[axis]! + bounds.max[axis]!) / 2)) as unknown as Vec3;
  const pivot = new Vector3().setFromMatrixPosition(worldMatrix(scene, units[0]!));
  return [pivot.x, pivot.y, pivot.z];
}
