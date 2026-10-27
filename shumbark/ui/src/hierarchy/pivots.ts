/**
 * Pivots, as Affect Pivot Only and Affect Object Only work them. An object's pivot is its transform: what it
 * turns and scales about, and what its children hang from. Geometry may sit apart from its pivot by an offset.
 * Moving or turning only the pivot leaves the geometry and the children where they stand; moving, turning or
 * scaling only the object moves the geometry against the pivot and leaves the children be. Neither is keyed:
 * a pivot that moves takes the object's keys along, as edits with Auto Key off do.
 */
import { Matrix3, Matrix4, Quaternion, Vector3 } from "three";
import { nodeMesh } from "../document/evaluate";
import { fileCoordinate, isGeometry, isObject, IDENTITY, type GeometryNode, type ObjectNode, type SceneNode, type Transform, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { isIdentityTransform, matrixTransform, rotationQuaternion, transformMatrix } from "../document/transforms";
import { meshBounds } from "../geometry/mesh/polymesh";
import { rebase } from "./linking";
import { descendantsOf, geometryMatrix, parentMatrix, parentOf, topLevel, worldMatrix } from "./links";
import { inParentSpace, localTurn, worldPosition } from "./moves";

const DEGREES = Math.PI / 180;
const turnOf = (axis: Vec3, degrees: number) => new Quaternion().setFromAxisAngle(new Vector3(...axis), degrees * DEGREES);
const quaternionOf = (matrix: Matrix4) => { const turn = new Quaternion(); matrix.decompose(new Vector3(), turn, new Vector3()); return turn; };
const withOffset = (node: GeometryNode, offset: Matrix4): GeometryNode => {
  const transform = matrixTransform(offset, node.offset?.rotation);
  if (!isIdentityTransform(transform)) return { ...node, offset: transform };
  const { offset: _, ...rest } = node;
  return rest as GeometryNode;
};

/**
 * Gives each object among `ids` the pivot `next` says (a transform under its parent; undefined leaves it), with
 * its geometry and its children kept where they stand.
 */
function setPivots(scene: Scene, ids: readonly string[], next: (node: ObjectNode) => Transform | undefined): Scene {
  const changes = new Map<string, { transform: Transform; change: Matrix4 }>();
  for (const id of new Set(ids)) {
    const node = scene.nodes.find((item) => item.id === id);
    if (!node || !isObject(node)) continue;
    const transform = next(node);
    if (!transform || sameTransform(transform, node.transform)) continue;
    // From the old pivot's space to the new one's: what keeps geometry and children in place.
    changes.set(id, { transform, change: transformMatrix(transform).invert().multiply(transformMatrix(node.transform)) });
  }
  if (changes.size === 0) return scene;
  const nodes = scene.nodes.map((node): SceneNode => {
    if (!isObject(node)) return node;
    let out: ObjectNode = node;
    const own = changes.get(node.id);
    if (own) {
      out = { ...out, transform: own.transform };
      if (isGeometry(out)) out = withOffset(out, own.change.clone().multiply(transformMatrix(out.offset ?? IDENTITY)));
      out = shiftKeys(out, node.transform, own.transform);
    }
    const parent = parentOf(node);
    const above = parent === undefined ? undefined : changes.get(parent);
    return above ? rebase(out, above.change) : out;
  });
  return { ...scene, nodes };
}

const sameTransform = (a: Transform, b: Transform) =>
  (["position", "rotation", "scale"] as const).every((part) => a[part].every((value, axis) => value === b[part][axis]));

/** The keys of a pivot that moved by itself go along, each value by the same change, as with Auto Key off. */
function shiftKeys(node: ObjectNode, before: Transform, after: Transform): ObjectNode {
  const animation = node.animation;
  if (!animation) return node;
  const shifted = { ...animation };
  for (const part of ["position", "rotation"] as const) {
    const track = animation[part];
    if (!track?.length || before[part].every((value, axis) => value === after[part][axis])) continue;
    shifted[part] = track.map((key) => ({ ...key, value: key.value.map((value, axis) => value + after[part][axis]! - before[part][axis]!) as unknown as Vec3 }));
  }
  return { ...node, animation: shifted };
}

/** Affect Pivot Only: moves the pivots by a world-space offset. */
export function movePivots(scene: Scene, ids: readonly string[], offset: Vec3): Scene {
  if (offset.every((value) => value === 0)) return scene;
  return setPivots(scene, topLevel(scene, ids), (node) => {
    const [dx, dy, dz] = inParentSpace(scene, node, offset);
    const [x, y, z] = node.transform.position;
    return { ...node.transform, position: [fileCoordinate(x + dx), fileCoordinate(y + dy), fileCoordinate(z + dz)] };
  });
}

/** Affect Pivot Only: turns each pivot about a world-space axis through itself. */
export function rotatePivots(scene: Scene, ids: readonly string[], axis: Vec3, degrees: number): Scene {
  if (degrees === 0) return scene;
  const turn = turnOf(axis, degrees);
  return setPivots(scene, topLevel(scene, ids), (node) => ({
    ...node.transform, rotation: matrixTransform(new Matrix4().makeRotationFromQuaternion(localTurn(parentMatrix(scene, node), turn).multiply(rotationQuaternion(node.transform.rotation))), node.transform.rotation).rotation,
  }));
}

/** The middle of an object's geometry in the world; for a group, of its members' geometry. */
export function geometryCenter(scene: Scene, node: ObjectNode): Vector3 | undefined {
  const owners = isGeometry(node) ? [node] : node.type === "group" ? descendantsOf(scene, node.id).flatMap((id) => {
    const member = scene.nodes.find((item) => item.id === id);
    return member && isGeometry(member) && !member.hidden ? [member] : [];
  }) : [];
  const low = new Vector3(Infinity, Infinity, Infinity), high = new Vector3(-Infinity, -Infinity, -Infinity), corner = new Vector3();
  for (const owner of owners) {
    const { min, max } = meshBounds(nodeMesh(owner));
    const matrix = geometryMatrix(scene, owner.id);
    for (let index = 0; index < 8; index += 1) {
      corner.set(index & 1 ? max[0] : min[0], index & 2 ? max[1] : min[1], index & 4 ? max[2] : min[2]).applyMatrix4(matrix);
      low.min(corner);
      high.max(corner);
    }
  }
  return Number.isFinite(low.x) ? low.add(high).multiplyScalar(0.5) : undefined;
}

/** Center to Object: each pivot to the middle of its geometry (a group's, of its members'). */
export function centerPivots(scene: Scene, ids: readonly string[]): Scene {
  return setPivots(scene, ids, (node) => {
    const middle = geometryCenter(scene, node);
    if (!middle) return undefined;
    const [dx, dy, dz] = inParentSpace(scene, node, middle.sub(worldPosition(scene, node.id)).toArray() as unknown as Vec3);
    const [x, y, z] = node.transform.position;
    return { ...node.transform, position: [fileCoordinate(x + dx), fileCoordinate(y + dy), fileCoordinate(z + dz)] };
  });
}

/** Align to Object or Align to World: each pivot turned to its geometry's axes or to the world's. */
export function alignPivots(scene: Scene, ids: readonly string[], to: "object" | "world"): Scene {
  return setPivots(scene, ids, (node) => {
    if (to === "object" && !(isGeometry(node) && node.offset)) return undefined;
    const target = to === "object" ? quaternionOf(geometryMatrix(scene, node.id)) : new Quaternion();
    // The pivot's turn in the world becomes the target's; its parent's turn is taken off again.
    const parent = parentMatrix(scene, node);
    const local = parent ? quaternionOf(parent).invert().multiply(target) : target;
    return { ...node.transform, rotation: matrixTransform(new Matrix4().makeRotationFromQuaternion(local), node.transform.rotation).rotation };
  });
}

/** Reset Pivot: the pivot back where the geometry's own centre and axes are; its offset folds into the transform. */
export function resetPivots(scene: Scene, ids: readonly string[]): Scene {
  return setPivots(scene, ids, (node) => (isGeometry(node) && node.offset
    ? matrixTransform(transformMatrix(node.transform).multiply(transformMatrix(node.offset)), node.transform.rotation) : undefined));
}

/** Changes each geometry's offset to what `next` gives from its pivot's world matrix; the pivot and the children stay. */
function setOffsets(scene: Scene, ids: readonly string[], next: (node: GeometryNode, world: Matrix4) => Matrix4 | undefined): Scene {
  const chosen = new Set(ids);
  let changed = false;
  const nodes = scene.nodes.map((node): SceneNode => {
    if (!isGeometry(node) || !chosen.has(node.id)) return node;
    const offset = next(node, worldMatrix(scene, node.id));
    if (!offset) return node;
    const out = withOffset(node, offset);
    if (out.offset === node.offset) return node;
    changed = true;
    return out;
  });
  return changed ? { ...scene, nodes } : scene;
}

const offsetMatrix = (node: GeometryNode) => transformMatrix(node.offset ?? IDENTITY);
/** A world-space change of the pivot's surroundings, as the pivot's own space sees it. */
const inPivotSpace = (world: Matrix4, change: Matrix4) => new Matrix4().setFromMatrix3(new Matrix3().setFromMatrix4(world)).invert().multiply(change).multiply(new Matrix4().setFromMatrix3(new Matrix3().setFromMatrix4(world)));

/** Affect Object Only: moves the geometry by a world-space offset, the pivot staying. */
export function moveObjects(scene: Scene, ids: readonly string[], offset: Vec3): Scene {
  if (offset.every((value) => value === 0)) return scene;
  return setOffsets(scene, ids, (node, world) => inPivotSpace(world, new Matrix4().makeTranslation(...offset)).multiply(offsetMatrix(node)));
}

/** Affect Object Only: turns the geometry about a world-space axis through its pivot. */
export function rotateObjects(scene: Scene, ids: readonly string[], axis: Vec3, degrees: number): Scene {
  if (degrees === 0) return scene;
  const turn = new Matrix4().makeRotationFromQuaternion(turnOf(axis, degrees));
  return setOffsets(scene, ids, (node, world) => inPivotSpace(world, turn).multiply(offsetMatrix(node)));
}

/** Affect Object Only: scales the geometry uniformly about its pivot. */
export function scaleObjects(scene: Scene, ids: readonly string[], factor: number): Scene {
  if (factor === 1 || !(factor > 0)) return scene;
  return setOffsets(scene, ids, (node) => new Matrix4().makeScale(factor, factor, factor).multiply(offsetMatrix(node)));
}

/** Center to Pivot: each geometry moved so its middle meets its pivot. */
export function centerObjects(scene: Scene, ids: readonly string[]): Scene {
  return setOffsets(scene, ids, (node, world) => {
    const middle = geometryCenter(scene, node);
    return middle && inPivotSpace(world, new Matrix4().makeTranslation(worldPosition(scene, node.id).sub(middle))).multiply(offsetMatrix(node));
  });
}

/** Align to Pivot or Align to World: each geometry turned about its pivot to the pivot's axes or to the world's. */
export function alignObjects(scene: Scene, ids: readonly string[], to: "pivot" | "world"): Scene {
  return setOffsets(scene, ids, (node, world) => {
    const own = quaternionOf(offsetMatrix(node));
    // The turn, in the pivot's space, that takes the geometry's axes to the pivot's, or on to the world's.
    const undo = to === "pivot" ? own.clone().invert() : own.clone().multiply(quaternionOf(world)).invert();
    return new Matrix4().makeRotationFromQuaternion(undo).multiply(offsetMatrix(node));
  });
}
