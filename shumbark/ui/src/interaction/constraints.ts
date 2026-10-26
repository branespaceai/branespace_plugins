/**
 * Axis constraints for moves and rotations, as in the classic modeller: X, Y or Z alone, or the XY, YZ or ZX
 * plane, in the view's frame (the screen's axes in orthographic views, the world's in Perspective). A move
 * follows the point on the line or plane through the transform centre that the pointer's ray points at; a
 * plane seen edge-on falls back to its axis the view sees best, and an axis seen end-on to the pointer's
 * motion up the screen, which the caller measures.
 */
import { Vector3, type Ray } from "three";
import type { Vec3 } from "../document/nodes";
import { tidy } from "../document/nodes";

export type Constraint = "x" | "y" | "z" | "xy" | "yz" | "zx";
export const PLANE_CONSTRAINTS: readonly Constraint[] = ["xy", "yz", "zx"];
export const CONSTRAINT_LABELS: Readonly<Record<Constraint, string>> = { x: "X", y: "Y", z: "Z", xy: "XY", yz: "YZ", zx: "ZX" };
/** Which axes of the frame (0 right, 1 up, 2 towards the viewer) a constraint allows. */
export const CONSTRAINT_AXES: Readonly<Record<Constraint, readonly Axis[]>> = { x: [0], y: [1], z: [2], xy: [0, 1], yz: [1, 2], zx: [2, 0] };
/** The axis a rotation turns about: an axis constraint's own, or the one a plane constraint leaves out. */
export const ROTATION_AXIS: Readonly<Record<Constraint, Axis>> = { x: 0, y: 1, z: 2, xy: 2, yz: 0, zx: 1 };
export const AXIS_LABELS = ["X", "Y", "Z"] as const;

export type Axis = 0 | 1 | 2;
export interface Frame { readonly right: Vec3; readonly up: Vec3; readonly normal: Vec3 }
export const frameAxis = (frame: Frame, axis: Axis): Vec3 => (axis === 0 ? frame.right : axis === 1 ? frame.up : frame.normal);

/** F8 goes round the planes, starting from XY when an axis is chosen. */
export function nextPlane(current: Constraint): Constraint {
  const at = PLANE_CONSTRAINTS.indexOf(current);
  return at < 0 ? "xy" : PLANE_CONSTRAINTS[(at + 1) % PLANE_CONSTRAINTS.length]!;
}

/** Below this, a plane counts as seen edge-on and an axis as seen end-on. */
const GRAZING = 0.03;

/** The point on the line or plane through `anchor` spanned by `axes` that the ray points at; undefined when the view grazes it. */
export function constrainedPoint(ray: Ray, anchor: Vector3, axes: readonly Vector3[], line: boolean): Vector3 | undefined {
  if (axes.length === 2) {
    const normal = new Vector3().crossVectors(axes[0]!, axes[1]!).normalize();
    const facing = ray.direction.dot(normal);
    if (Math.abs(facing) < GRAZING) return undefined;
    const t = anchor.clone().sub(ray.origin).dot(normal) / facing;
    if (!line && t < 0) return undefined;
    return ray.at(t, new Vector3());
  }
  // The point of the axis line nearest the ray: s = (b·e - d) / (1 - b²) for unit directions.
  const axis = axes[0]!;
  const b = axis.dot(ray.direction);
  const denominator = 1 - b * b;
  if (denominator < GRAZING * GRAZING) return undefined;
  const w = anchor.clone().sub(ray.origin);
  const s = (b * ray.direction.dot(w) - axis.dot(w)) / denominator;
  return anchor.clone().addScaledVector(axis, s);
}

/**
 * How far a move under `constraint` has gone between the press's ray and the current one; undefined when the
 * only allowed axis is seen end-on.
 */
export function constrainedOffset(constraint: Constraint, frame: Frame, anchor: Vec3, from: Ray, to: Ray, line: boolean): Vector3 | undefined {
  const at = new Vector3(...anchor);
  let axes = CONSTRAINT_AXES[constraint].map((axis) => new Vector3(...frameAxis(frame, axis)));
  let start = constrainedPoint(from, at, axes, line);
  let end = constrainedPoint(to, at, axes, line);
  if ((!start || !end) && axes.length === 2) {
    // Edge-on, the plane's axis that lies most across the view is the one the pointer can still move along.
    axes = [Math.abs(axes[0]!.dot(to.direction)) <= Math.abs(axes[1]!.dot(to.direction)) ? axes[0]! : axes[1]!];
    start = constrainedPoint(from, at, axes, line);
    end = constrainedPoint(to, at, axes, line);
  }
  return start && end ? end.sub(start) : undefined;
}

/** An offset with each allowed component rounded to whole grid squares, the others dropped. */
export function snapOffset(offset: Vector3, frame: Frame, constraint: Constraint, spacing: number): Vector3 {
  const out = new Vector3();
  for (const axis of CONSTRAINT_AXES[constraint]) {
    const direction = new Vector3(...frameAxis(frame, axis));
    out.addScaledVector(direction, tidy(Math.round(offset.dot(direction) / spacing) * spacing));
  }
  return out;
}
