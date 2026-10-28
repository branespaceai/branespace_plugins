/**
 * A spline used as a path: points along it by how far along they are, measured either along its length or
 * spline segment by segment, the way along it there, and frames that travel along it, as Loft, the path
 * controller and the Spacing Tool need. A path is the first spline of a shape, as the classic modeller took it.
 */
import { shapePolylines, type Interpolation, type Polyline, type Shape } from "./spline";

export type Point = readonly [number, number, number];

const sub = (a: Point, b: Point): Point => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a: Point, b: Point): Point => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const scale = (a: Point, s: number): Point => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a: Point, b: Point) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const cross = (a: Point, b: Point): Point => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const unit = (a: Point): Point => { const length = Math.hypot(a[0], a[1], a[2]); return length > 1e-12 ? [a[0] / length, a[1] / length, a[2] / length] : [0, 0, 0]; };
const lerp = (a: Point, b: Point, t: number): Point => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

/** A path's polyline with how far along it each point lies, by length and by spline segment. */
export interface PathLine {
  readonly points: readonly Point[];
  readonly closed: boolean;
  /** Distance from the start to each point; a closed path's last entry is its whole length, back at the start. */
  readonly lengths: readonly number[];
  /** Each point's place by segment: segment index plus the step's fraction of it, over the segment count. */
  readonly spans: readonly number[];
  readonly length: number;
  /** Where the line turns sharply, by point. */
  readonly sharp: readonly boolean[];
}

/** The shape's first spline as a path, or undefined when it has none of two knots or more. */
export function pathLine(shape: Shape, interpolation: Interpolation): PathLine | undefined {
  const line = shapePolylines(shape, interpolation)[0];
  return line && fromPolyline(line);
}

export function fromPolyline(line: Polyline): PathLine | undefined {
  const count = line.points.length / 3;
  if (count < 2) return undefined;
  const points = Array.from({ length: count }, (_, index): Point => [line.points[index * 3]!, line.points[index * 3 + 1]!, line.points[index * 3 + 2]!]);
  const lengths = [0];
  const steps = line.closed ? count : count - 1;
  for (let index = 1; index <= steps; index += 1) lengths.push(lengths[index - 1]! + Math.hypot(...sub(points[index % count]!, points[index - 1]!)));
  // Each segment spans an equal share of the path, its points evenly within it.
  const segments = line.starts.length - 1;
  const spans: number[] = [];
  for (let segment = 0; segment < segments; segment += 1) {
    // A segment runs from its knot to the next one: an open line's last segment ends on its last point.
    const from = line.starts[segment]!, to = segment === segments - 1 && !line.closed ? count - 1 : line.starts[segment + 1]!;
    for (let index = from; index < to; index += 1) spans.push((segment + (index - from) / (to - from)) / segments);
  }
  // The end: an open line's last point, or a closed one's way back to its first.
  spans.push(1);
  return { points, closed: line.closed, lengths, spans, length: lengths.at(-1)!, sharp: Array.from(line.sharp, (value) => value === 1) };
}

/**
 * Where on the path a fraction from 0 to 1 lands: along its length with `even`, else segment by segment (each
 * spline segment taking an equal share however long it is). Returns the piece it falls in and how far into it.
 */
export function locate(path: PathLine, fraction: number, even: boolean): { readonly piece: number; readonly t: number } {
  const marks = even ? path.lengths : path.spans;
  const total = even ? path.length : 1;
  const target = Math.min(1, Math.max(0, fraction)) * total;
  const pieces = marks.length - 1;
  let low = 0, high = pieces;
  while (high - low > 1) {
    const middle = (low + high) >> 1;
    if (marks[middle]! <= target) low = middle; else high = middle;
  }
  const span = marks[low + 1]! - marks[low]!;
  return { piece: Math.min(low, pieces - 1), t: span > 0 ? Math.min(1, Math.max(0, (target - marks[low]!) / span)) : 0 };
}

const pointOf = (path: PathLine, index: number) => path.points[index % path.points.length]!;

/** The point at a fraction of the way along the path. */
export function pointAt(path: PathLine, fraction: number, even: boolean): Point {
  const { piece, t } = locate(path, fraction, even);
  return lerp(pointOf(path, piece), pointOf(path, piece + 1), t);
}

/** The way along the path at a fraction of it: the direction of the piece there, blended towards its neighbours near its ends. */
export function tangentAt(path: PathLine, fraction: number, even: boolean): Point {
  const { piece, t } = locate(path, fraction, even);
  const direction = (index: number) => unit(sub(pointOf(path, index + 1), pointOf(path, index)));
  const pieces = path.points.length - (path.closed ? 0 : 1);
  const here = direction(piece);
  if (t < 0.5 && (piece > 0 || path.closed)) return unit(lerp(direction((piece - 1 + pieces) % pieces), here, 0.5 + t));
  if (t > 0.5 && (piece < pieces - 1 || path.closed)) return unit(lerp(here, direction((piece + 1) % pieces), t - 0.5));
  return here;
}

export interface Frame {
  readonly point: Point;
  /** Along the path. */
  readonly tangent: Point;
  /** Across it: a section's X runs along `normal`, its Y along `binormal`. */
  readonly normal: Point;
  readonly binormal: Point;
}

/**
 * Frames at points along a path. Upright frames keep their binormal as near the path's own Z as the path allows,
 * as unbanked lofts stand; `banking` lets them travel with as little twist as possible instead (double reflection),
 * so they lean into a path that climbs as it turns. Each frame's tangent is the mean of the pieces either side.
 */
export function pathFrames(points: readonly Point[], closed: boolean, banking: boolean): Frame[] {
  const count = points.length;
  if (count < 2) return [];
  const tangents = points.map((point, index) => {
    const before = index > 0 ? sub(point, points[index - 1]!) : closed ? sub(point, points[count - 1]!) : undefined;
    const after = index < count - 1 ? sub(points[index + 1]!, point) : closed ? sub(points[0]!, point) : undefined;
    return unit(add(before ? unit(before) : [0, 0, 0], after ? unit(after) : [0, 0, 0]));
  });
  for (let index = 0; index < count; index += 1) if (dot(tangents[index]!, tangents[index]!) === 0) tangents[index] = tangents[index - 1] ?? unit(sub(points[1]!, points[0]!));
  const upright = (tangent: Point, previous?: Point): Point => {
    const z: Point = [0, 0, 1];
    let binormal = sub(z, scale(tangent, dot(z, tangent)));
    if (Math.hypot(...binormal) < 1e-6) binormal = previous ? sub(previous, scale(tangent, dot(previous, tangent))) : sub([0, 1, 0], scale(tangent, tangent[1]));
    return unit(binormal);
  };
  const binormals: Point[] = [upright(tangents[0]!)];
  for (let index = 1; index < count; index += 1) {
    if (!banking) { binormals.push(upright(tangents[index]!, binormals[index - 1])); continue; }
    // Double reflection (Wang et al.): first in the plane halfway between the points, then between the tangents.
    const step = sub(points[index]!, points[index - 1]!), c1 = dot(step, step);
    const previous = binormals[index - 1]!, tangent = tangents[index - 1]!, next = tangents[index]!;
    if (c1 < 1e-24) { binormals.push(previous); continue; }
    const reflect = (value: Point, axis: Point, c: number) => sub(value, scale(axis, (2 / c) * dot(axis, value)));
    const rl = reflect(previous, step, c1), tl = reflect(tangent, step, c1);
    const v2 = sub(next, tl), c2 = dot(v2, v2);
    binormals.push(unit(c2 < 1e-24 ? rl : reflect(rl, v2, c2)));
  }
  return points.map((point, index) => {
    const tangent = tangents[index]!, binormal = binormals[index]!;
    return { point, tangent, binormal, normal: unit(cross(binormal, tangent)) };
  });
}

/** A frame at a fraction of the way along a path, upright, for the objects the path controller and the Spacing Tool place. */
export function frameAt(path: PathLine, fraction: number, even: boolean): Frame {
  const point = pointAt(path, fraction, even), tangent = tangentAt(path, fraction, even);
  const z: Point = [0, 0, 1];
  let binormal = sub(z, scale(tangent, dot(z, tangent)));
  if (Math.hypot(...binormal) < 1e-6) binormal = [0, 1, 0];
  binormal = unit(binormal);
  return { point, tangent, binormal, normal: unit(cross(binormal, tangent)) };
}

/** How sharply the path turns at a fraction of it, signed about its Z, in radians per unit of length: what banking leans into. */
export function turnAt(path: PathLine, fraction: number, even: boolean, reach: number): number {
  const length = Math.max(path.length, 1e-9);
  const step = Math.max(1e-4, reach) / length;
  const a = tangentAt(path, Math.max(0, fraction - step), even), b = tangentAt(path, Math.min(1, fraction + step), even);
  const angle = Math.atan2(cross(a, b)[2], dot(a, b));
  return angle / (2 * step * length);
}
