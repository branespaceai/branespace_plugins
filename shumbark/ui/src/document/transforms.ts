/**
 * Object transforms as scene files store them, and the edits that turn and scale objects. Rotations are XYZ
 * Euler degrees applied X first, then Y, then Z about the world axes (three.js order "ZYX"). Saved files
 * depend on that, so the convention lives here and nowhere else.
 */
import { Euler, Matrix4, Quaternion, Vector3 } from "three";
import { updatePrimitives } from "./edits";
import { fileCoordinate, fileScale, tidy, type Transform, type Vec3 } from "./nodes";
import type { Scene } from "./scene";

export const EULER_ORDER = "ZYX";
const DEGREES = Math.PI / 180;
const euler = new Euler();
const turnBuffer = new Quaternion();
const positionBuffer = new Vector3();
const scaleBuffer = new Vector3();

export function rotationQuaternion(rotation: Vec3, target = new Quaternion()): Quaternion {
  return target.setFromEuler(euler.set(rotation[0] * DEGREES, rotation[1] * DEGREES, rotation[2] * DEGREES, EULER_ORDER));
}

/** Degrees for a rotation; each angle comes out between -180 and 180. */
export function rotationDegrees(rotation: Quaternion): Vec3 {
  euler.setFromQuaternion(rotation, EULER_ORDER);
  return [tidy(euler.x / DEGREES), tidy(euler.y / DEGREES), tidy(euler.z / DEGREES)];
}

/** An object's object-to-world matrix. */
export function transformMatrix(transform: Transform, target = new Matrix4()): Matrix4 {
  return target.compose(positionBuffer.set(...transform.position), rotationQuaternion(transform.rotation, turnBuffer), scaleBuffer.set(...transform.scale));
}

/** Turn objects by `degrees` about a world-space unit `axis` through `center`, or else through each object's pivot. */
export function rotateNodes(scene: Scene, ids: readonly string[], axis: Vec3, degrees: number, center?: Vec3): Scene {
  if (degrees === 0) return scene;
  const turn = new Quaternion().setFromAxisAngle(new Vector3(...axis), degrees * DEGREES);
  return updatePrimitives(scene, ids, (node) => {
    const { transform } = node;
    const rotation = rotationDegrees(turn.clone().multiply(rotationQuaternion(transform.rotation)));
    const position = center ? around(transform.position, center, (offset) => offset.applyQuaternion(turn)) : transform.position;
    return { ...node, transform: { ...transform, rotation, position } };
  });
}

/** Scale objects uniformly by `factor` about `center`, or else about each object's pivot. */
export function scaleNodes(scene: Scene, ids: readonly string[], factor: number, center?: Vec3): Scene {
  if (factor === 1 || !(factor > 0)) return scene;
  return updatePrimitives(scene, ids, (node) => {
    const { transform } = node;
    const [x, y, z] = transform.scale;
    const scale: Vec3 = [tidy(fileScale(x * factor)), tidy(fileScale(y * factor)), tidy(fileScale(z * factor))];
    const position = center ? around(transform.position, center, (offset) => offset.multiplyScalar(factor)) : transform.position;
    return { ...node, transform: { ...transform, scale, position } };
  });
}

function around(position: Vec3, center: Vec3, change: (offset: Vector3) => Vector3): Vec3 {
  const point = change(new Vector3(...position).sub(new Vector3(...center))).add(new Vector3(...center));
  return [fileCoordinate(point.x), fileCoordinate(point.y), fileCoordinate(point.z)];
}
