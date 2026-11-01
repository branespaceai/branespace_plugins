/**
 * Free-form deformation: a lattice of control points, 2, 3 or 4 a side, fitted to the box round the points it
 * receives, bends the space inside it as its control points move (Bernstein polynomials, as Sederberg and Parry
 * made it). The control points' moves are kept as fractions of the box, so the lattice follows the object below
 * it when that changes size, and points stay where they are until a control point moves.
 */
import { Vector3, type Matrix4 } from "three";
import type { Vec3 } from "../shapes/spline";

/** How far a control point may move, in sizes of the lattice's box: a flat object's box is a hundredth of its longest side deep. */
export const LATTICE_MOVE_LIMIT = 1e6;

/** The box a lattice fits: its corner and size, a flat side given a hundredth of the longest so the lattice keeps some depth. */
export interface LatticeBox { readonly min: Vec3; readonly size: Vec3 }

export function latticeBox(positions: Float32Array): LatticeBox {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (let index = 0; index < positions.length; index += 1) {
    const axis = index % 3;
    min[axis] = Math.min(min[axis]!, positions[index]!);
    max[axis] = Math.max(max[axis]!, positions[index]!);
  }
  if (positions.length === 0) return { min: [0, 0, 0], size: [1, 1, 1] };
  const longest = Math.max(max[0]! - min[0]!, max[1]! - min[1]!, max[2]! - min[2]!) || 1;
  const size = [0, 1, 2].map((axis) => Math.max(max[axis]! - min[axis]!, longest / 100));
  return { min: [0, 1, 2].map((axis) => (min[axis]! + max[axis]! - size[axis]!) / 2) as unknown as Vec3, size: size as unknown as Vec3 };
}

const BINOMIALS = [[1, 1], [1, 2, 1], [1, 3, 3, 1]];
/** How much each of a side's control points pulls at t, from 0 to 1 across the box. */
function weights(sides: number, t: number, out: number[]): number[] {
  const binomials = BINOMIALS[sides - 2]!;
  for (let index = 0; index < sides; index += 1) out[index] = binomials[index]! * t ** index * (1 - t) ** (sides - 1 - index);
  return out;
}

/** Positions moved by the lattice: each by the control points' moves, weighed by where it lies in the box. */
export function ffdPositions(positions: Float32Array, sides: number, moves: Float32Array | undefined): Float32Array {
  if (!moves || positions.length === 0) return positions;
  const { min, size } = latticeBox(positions);
  const out = new Float32Array(positions.length);
  const wx: number[] = [], wy: number[] = [], wz: number[] = [];
  for (let index = 0; index < positions.length; index += 3) {
    weights(sides, (positions[index]! - min[0]) / size[0], wx);
    weights(sides, (positions[index + 1]! - min[1]) / size[1], wy);
    weights(sides, (positions[index + 2]! - min[2]) / size[2], wz);
    let dx = 0, dy = 0, dz = 0;
    for (let k = 0, point = 0; k < sides; k += 1) {
      for (let j = 0; j < sides; j += 1) {
        for (let i = 0; i < sides; i += 1, point += 3) {
          const weight = wx[i]! * wy[j]! * wz[k]!;
          dx += weight * moves[point]!;
          dy += weight * moves[point + 1]!;
          dz += weight * moves[point + 2]!;
        }
      }
    }
    out[index] = positions[index]! + dx * size[0];
    out[index + 1] = positions[index + 1]! + dy * size[1];
    out[index + 2] = positions[index + 2]! + dz * size[2];
  }
  return out;
}

/** The control points where they stand, x, y and z each, x fastest, then y, then z: the order their moves keep. */
export function latticePoints(box: LatticeBox, sides: number, moves?: Float32Array): Float32Array {
  const out = new Float32Array(sides ** 3 * 3);
  for (let index = 0; index < out.length; index += 1) {
    const point = Math.floor(index / 3), axis = index % 3;
    const step = Math.floor(point / sides ** axis) % sides;
    out[index] = box.min[axis] + (step / (sides - 1) + (moves?.[index] ?? 0)) * box.size[axis];
  }
  return out;
}

/** The lattice's edges between neighbouring control points, as pairs of point numbers. */
export function latticeEdges(sides: number): Uint32Array {
  const pairs: number[] = [];
  for (let point = 0; point < sides ** 3; point += 1) {
    for (let axis = 0, stride = 1; axis < 3; axis += 1, stride *= sides) if (Math.floor(point / stride) % sides < sides - 1) pairs.push(point, point + stride);
  }
  return Uint32Array.from(pairs);
}

/** The moves after the control points `indices` were transformed by `matrix` in the object's own space. */
export function movedLattice(box: LatticeBox, sides: number, moves: Float32Array | undefined, indices: readonly number[], matrix: Matrix4): Float32Array {
  const points = latticePoints(box, sides, moves);
  const out = moves ? moves.slice() : new Float32Array(points.length);
  const point = new Vector3();
  for (const index of indices) {
    if (index < 0 || index >= sides ** 3) continue;
    point.fromArray(points, index * 3).applyMatrix4(matrix);
    for (let axis = 0; axis < 3; axis += 1) {
      const move = out[index * 3 + axis]! + (point.getComponent(axis) - points[index * 3 + axis]!) / box.size[axis];
      out[index * 3 + axis] = Math.min(LATTICE_MOVE_LIMIT, Math.max(-LATTICE_MOVE_LIMIT, move));
    }
  }
  return out;
}
