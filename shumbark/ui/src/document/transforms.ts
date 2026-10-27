/**
 * Object transforms as scene files store them. Rotations are XYZ Euler degrees applied X first, then Y, then
 * Z about the world axes (three.js order "ZYX"). Saved files depend on that, so the convention lives here and
 * nowhere else. The edits that move, turn and scale objects are in hierarchy/moves.ts.
 */
import { Euler, Matrix4, Quaternion, Vector3 } from "three";
import { fileCoordinate, fileScale, tidy, type Transform, type Vec3 } from "./nodes";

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

/**
 * Degrees for a rotation, as near `near` as they can be: the same turn has two sets of angles, each good for
 * any number of whole turns, and the one closest to `near` keeps keyed rotations turning the way they did.
 */
export function nearestDegrees(rotation: Quaternion, near: Vec3): Vec3 {
  const [x, y, z] = rotationDegrees(rotation);
  const closest = (angles: Vec3): Vec3 => angles.map((angle, axis) => tidy(angle + 360 * Math.round((near[axis]! - angle) / 360))) as unknown as Vec3;
  const distance = (angles: Vec3) => angles.reduce((sum, angle, axis) => sum + Math.abs(angle - near[axis]!), 0);
  const one = closest([x, y, z]), other = closest([x + 180, 180 - y, z + 180]);
  return distance(other) < distance(one) ? other : one;
}

/** An object's object-to-parent matrix: object-to-world for objects that hang from nothing. */
export function transformMatrix(transform: Transform, target = new Matrix4()): Matrix4 {
  return target.compose(positionBuffer.set(...transform.position), rotationQuaternion(transform.rotation, turnBuffer), scaleBuffer.set(...transform.scale));
}

/** The position, rotation and scale a matrix stands for, as a scene file accepts them; any shear is dropped. */
export function matrixTransform(matrix: Matrix4, near?: Vec3): Transform {
  const position = new Vector3(), rotation = new Quaternion(), scale = new Vector3();
  matrix.decompose(position, rotation, scale);
  return {
    position: [fileCoordinate(position.x), fileCoordinate(position.y), fileCoordinate(position.z)],
    rotation: near ? nearestDegrees(rotation, near) : rotationDegrees(rotation),
    scale: [tidy(fileScale(scale.x)), tidy(fileScale(scale.y)), tidy(fileScale(scale.z))],
  };
}

/** Whether a transform changes nothing. */
export const isIdentityTransform = (transform: Transform) =>
  transform.position.every((value) => value === 0) && transform.rotation.every((value) => value === 0) && transform.scale.every((value) => value === 1);
