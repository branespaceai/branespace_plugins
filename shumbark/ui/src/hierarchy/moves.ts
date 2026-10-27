/**
 * Moving, turning and scaling objects in world terms, wherever they hang. Only the top-level objects among
 * those named change, and whatever hangs from them follows. A change is carried into each object's parent's
 * space, so a move along the world's X axis moves an object along it whatever its parent's turn and scale.
 */
import { Matrix3, Matrix4, Quaternion, Vector3 } from "three";
import { updateObjects } from "../document/edits";
import { fileCoordinate, fileScale, tidy, type ObjectNode, type Vec3 } from "../document/nodes";
import type { Scene } from "../document/scene";
import { rotationDegrees, rotationQuaternion } from "../document/transforms";
import { parentMatrix, topLevel, worldMatrix } from "./links";

const DEGREES = Math.PI / 180;

/** A world-space change of position, as the parent of `node` sees it. */
export function inParentSpace(scene: Scene, node: ObjectNode, offset: Vec3): Vec3 {
  const parent = parentMatrix(scene, node);
  if (!parent) return offset;
  const local = new Vector3(...offset).applyMatrix3(new Matrix3().setFromMatrix4(parent).invert());
  return [local.x, local.y, local.z];
}

/** A turn about world axes, as it turns things inside `parent` (the world itself when undefined). */
export function localTurn(parent: Matrix4 | undefined, turn: Quaternion): Quaternion {
  if (!parent) return turn.clone();
  const own = new Quaternion();
  parent.decompose(new Vector3(), own, new Vector3());
  const local = own.clone().invert().multiply(turn).multiply(own);
  // Inside a mirroring parent the same turn in the world is the mirrored turn.
  return parent.determinant() < 0 ? local.set(local.x, -local.y, -local.z, local.w) : local;
}

/** Where a node's pivot stands in the world. */
export const worldPosition = (scene: Scene, id: string): Vector3 => new Vector3().setFromMatrixPosition(worldMatrix(scene, id));

/** The position under its parent that puts a node's pivot at a world point, within the file's range. */
function positionAt(scene: Scene, node: ObjectNode, point: Vector3): Vec3 {
  const parent = parentMatrix(scene, node);
  const local = parent ? point.clone().applyMatrix4(parent.clone().invert()) : point;
  return [fileCoordinate(local.x), fileCoordinate(local.y), fileCoordinate(local.z)];
}

/** Move objects by a world-space offset, within the coordinate range a scene file accepts. */
export function translateNodes(scene: Scene, ids: readonly string[], offset: Vec3): Scene {
  if (offset.every((value) => value === 0)) return scene;
  return updateObjects(scene, topLevel(scene, ids), (node) => {
    const [x, y, z] = node.transform.position;
    const [dx, dy, dz] = inParentSpace(scene, node, offset);
    return { ...node, transform: { ...node.transform, position: [fileCoordinate(x + dx), fileCoordinate(y + dy), fileCoordinate(z + dz)] } };
  });
}

/** Turn objects by `degrees` about a world-space unit `axis` through `center`, or else through each object's pivot. */
export function rotateNodes(scene: Scene, ids: readonly string[], axis: Vec3, degrees: number, center?: Vec3): Scene {
  if (degrees === 0) return scene;
  const turn = new Quaternion().setFromAxisAngle(new Vector3(...axis), degrees * DEGREES);
  return updateObjects(scene, topLevel(scene, ids), (node) => {
    const rotation = rotationDegrees(localTurn(parentMatrix(scene, node), turn).multiply(rotationQuaternion(node.transform.rotation)));
    const position = center ? positionAt(scene, node, around(worldPosition(scene, node.id), center, (offset) => offset.applyQuaternion(turn))) : node.transform.position;
    return { ...node, transform: { ...node.transform, rotation, position } };
  });
}

/** Scale objects uniformly by `factor` about `center`, or else about each object's pivot. */
export function scaleNodes(scene: Scene, ids: readonly string[], factor: number, center?: Vec3): Scene {
  if (factor === 1 || !(factor > 0)) return scene;
  return updateObjects(scene, topLevel(scene, ids), (node) => {
    const [x, y, z] = node.transform.scale;
    const scale: Vec3 = [tidy(fileScale(x * factor)), tidy(fileScale(y * factor)), tidy(fileScale(z * factor))];
    const position = center ? positionAt(scene, node, around(worldPosition(scene, node.id), center, (offset) => offset.multiplyScalar(factor))) : node.transform.position;
    return { ...node, transform: { ...node.transform, scale, position } };
  });
}

function around(position: Vector3, center: Vec3, change: (offset: Vector3) => Vector3): Vector3 {
  const middle = new Vector3(...center);
  return change(position.clone().sub(middle)).add(middle);
}
