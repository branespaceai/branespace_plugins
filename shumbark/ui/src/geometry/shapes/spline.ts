/**
 * Splines as the classic modeller kept them: runs of knots, open or closed, joined by cubic Bezier segments. A
 * knot is a corner (no handles), smooth (its handles worked out from its neighbours), Bezier (handles in line
 * and as long as each other) or Bezier corner (handles free). A shape holds splines in its object's own space;
 * viewports, renders and the shape modifiers see each spline as a polyline with Steps points between knots.
 */
import { Matrix3, Matrix4, Vector3 } from "three";

export type Vec3 = readonly [number, number, number];
export type Controls = readonly [Vec3, Vec3, Vec3, Vec3];

export const KNOT_TYPES = ["corner", "smooth", "bezier", "bezier_corner"] as const;
export type KnotType = (typeof KNOT_TYPES)[number];
export const KNOT_LABELS: Readonly<Record<KnotType, string>> = { corner: "Corner", smooth: "Smooth", bezier: "Bezier", bezier_corner: "Bezier Corner" };

export interface Knot {
  readonly type: KnotType;
  readonly point: Vec3;
  /** The handles as offsets from the point. Only Bezier and Bezier corner knots keep their own; the others work theirs out. */
  readonly in: Vec3;
  readonly out: Vec3;
}
export interface Spline { readonly closed: boolean; readonly knots: readonly Knot[] }
export interface Shape { readonly splines: readonly Spline[] }

/** How a shape becomes polylines: Steps points between knots, none on straight segments with Optimize, or as many as a curve needs with Adaptive. */
export interface Interpolation { readonly steps: number; readonly optimize: boolean; readonly adaptive: boolean }
export const DEFAULT_INTERPOLATION: Interpolation = { steps: 6, optimize: true, adaptive: false };
export const MAX_STEPS = 100;

export const ZERO: Vec3 = [0, 0, 0];
export const EMPTY_SHAPE: Shape = { splines: [] };
const EPSILON = 1e-9;
/** Adaptive interpolation turns at most this far between points, in radians (3 degrees). */
const ADAPTIVE_TURN = Math.PI / 60;
/** Polylines turn sharply where the curve's direction jumps by more than this, in radians. */
const SHARP_TURN = 1e-3;

export const add = (a: Vec3, b: Vec3): Vec3 => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
export const sub = (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
export const scale = (a: Vec3, s: number): Vec3 => [a[0] * s, a[1] * s, a[2] * s];
export const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const size = (a: Vec3) => Math.hypot(a[0], a[1], a[2]);
export const lerp = (a: Vec3, b: Vec3, t: number): Vec3 => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const keepsHandles = (type: KnotType) => type === "bezier" || type === "bezier_corner";

export function makeKnot(type: KnotType, point: Vec3, handleIn: Vec3 = ZERO, handleOut: Vec3 = ZERO): Knot {
  return keepsHandles(type) ? { type, point, in: handleIn, out: handleOut } : { type, point, in: ZERO, out: ZERO };
}

export const segmentCount = (spline: Spline) => (spline.knots.length < 2 ? 0 : spline.closed ? spline.knots.length : spline.knots.length - 1);

/** The knots before and after `index`, round a closed spline; undefined past an open spline's ends. */
function neighbours(spline: Spline, index: number): readonly [Knot | undefined, Knot | undefined] {
  const { knots, closed } = spline;
  const count = knots.length;
  if (count < 2) return [undefined, undefined];
  const before = index > 0 ? knots[index - 1] : closed ? knots[count - 1] : undefined;
  const after = index < count - 1 ? knots[index + 1] : closed ? knots[0] : undefined;
  return [before, after];
}

/**
 * The handles a knot shows: its own for Bezier knots, none for corners, and for smooth knots a third of the way
 * to each neighbour, along the line through the two neighbours.
 */
export function knotHandles(spline: Spline, index: number): { readonly in: Vec3; readonly out: Vec3 } {
  const knot = spline.knots[index]!;
  if (keepsHandles(knot.type)) return knot;
  if (knot.type === "corner") return { in: ZERO, out: ZERO };
  const [before, after] = neighbours(spline, index);
  const at = knot.point;
  if (before && after) {
    const chord = sub(after.point, before.point);
    const length = size(chord);
    if (length < EPSILON) return { in: ZERO, out: ZERO };
    const along = scale(chord, 1 / length);
    return { in: scale(along, -size(sub(at, before.point)) / 3), out: scale(along, size(sub(after.point, at)) / 3) };
  }
  if (after) return { in: ZERO, out: scale(sub(after.point, at), 1 / 3) };
  if (before) return { in: scale(sub(before.point, at), 1 / 3), out: ZERO };
  return { in: ZERO, out: ZERO };
}

/** The four control points of the segment from knot `index` to the next. */
export function segmentControls(spline: Spline, index: number): Controls {
  const next = (index + 1) % spline.knots.length;
  const a = spline.knots[index]!, b = spline.knots[next]!;
  return [a.point, add(a.point, knotHandles(spline, index).out), add(b.point, knotHandles(spline, next).in), b.point];
}

export function bezierAt(c: Controls, t: number): Vec3 {
  const u = 1 - t;
  const a = u * u * u, b = 3 * u * u * t, d = 3 * u * t * t, e = t * t * t;
  return [0, 1, 2].map((axis) => a * c[0][axis]! + b * c[1][axis]! + d * c[2][axis]! + e * c[3][axis]!) as unknown as Vec3;
}

/** The curve's derivative; zero where a handle of zero length meets its knot. */
export function bezierTangent(c: Controls, t: number): Vec3 {
  const u = 1 - t;
  const a = 3 * u * u, b = 6 * u * t, d = 3 * t * t;
  return [0, 1, 2].map((axis) => a * (c[1][axis]! - c[0][axis]!) + b * (c[2][axis]! - c[1][axis]!) + d * (c[3][axis]! - c[2][axis]!)) as unknown as Vec3;
}

/** The segment split at `t` into two that draw the same curve (de Casteljau). */
export function splitControls(c: Controls, t: number): readonly [Controls, Controls] {
  const ab = lerp(c[0], c[1], t), bc = lerp(c[1], c[2], t), cd = lerp(c[2], c[3], t);
  const abc = lerp(ab, bc, t), bcd = lerp(bc, cd, t);
  const middle = lerp(abc, bcd, t);
  return [[c[0], ab, abc, middle], [middle, bcd, cd, c[3]]];
}

/** Which way the curve leaves its start and arrives at its end, even where a handle has no length. */
export function startDirection(c: Controls): Vec3 {
  for (const point of [c[1], c[2], c[3]]) { const d = sub(point, c[0]); if (size(d) > EPSILON) return d; }
  return ZERO;
}
export function endDirection(c: Controls): Vec3 {
  for (const point of [c[2], c[1], c[0]]) { const d = sub(c[3], point); if (size(d) > EPSILON) return d; }
  return ZERO;
}

function angleBetween(a: Vec3, b: Vec3): number {
  const la = size(a), lb = size(b);
  if (la < EPSILON || lb < EPSILON) return 0;
  return Math.acos(Math.max(-1, Math.min(1, dot(a, b) / (la * lb))));
}

/** Whether the segment draws a straight line: both handles on the chord between its knots. */
export function isStraight(c: Controls): boolean {
  const chord = sub(c[3], c[0]);
  const length = size(chord);
  if (length < EPSILON) return size(sub(c[1], c[0])) < EPSILON && size(sub(c[2], c[3])) < EPSILON;
  for (const handle of [c[1], c[2]]) {
    const offset = sub(handle, c[0]);
    const along = dot(offset, chord) / length;
    if (along < -length * 1e-9 || along > length * (1 + 1e-9)) return false;
    if (size(sub(offset, scale(chord, along / length))) > length * 1e-6) return false;
  }
  return true;
}

/** Points between the segment's knots: none on straight segments with Optimize or Adaptive, else Steps, or what the curve needs. */
export function stepsFor(c: Controls, interpolation: Interpolation): number {
  if ((interpolation.optimize || interpolation.adaptive) && isStraight(c)) return 0;
  if (!interpolation.adaptive) return Math.max(0, Math.min(MAX_STEPS, Math.round(interpolation.steps)));
  let turn = 0;
  let last = bezierTangent(c, 0);
  for (let sample = 1; sample <= 16; sample += 1) {
    const next = bezierTangent(c, sample / 16);
    turn += angleBetween(last, next);
    last = next;
  }
  return Math.min(MAX_STEPS, Math.max(0, Math.ceil(turn / ADAPTIVE_TURN) - 1));
}

/** One spline as the viewports and modifiers see it. */
export interface Polyline {
  /** Which spline of the shape it draws. */
  readonly spline: number;
  readonly closed: boolean;
  /** x, y, z of each point; a closed polyline does not repeat its first point. */
  readonly points: Float32Array;
  /** 1 where the line turns sharply (at corners), so smoothing stops there. */
  readonly sharp: Uint8Array;
  /** The point each segment starts at; the last entry is the point count. */
  readonly starts: Uint32Array;
}

/** The spline as a polyline; undefined with fewer than two knots. */
export function splinePolyline(spline: Spline, index: number, interpolation: Interpolation): Polyline | undefined {
  const segments = segmentCount(spline);
  if (segments === 0) return undefined;
  const points: number[] = [];
  const sharp: number[] = [];
  const starts: number[] = [];
  const controls = Array.from({ length: segments }, (_, segment) => segmentControls(spline, segment));
  for (let segment = 0; segment < segments; segment += 1) {
    const c = controls[segment]!;
    starts.push(points.length / 3);
    const before = segment > 0 ? controls[segment - 1] : spline.closed ? controls[segments - 1] : undefined;
    points.push(...c[0]);
    sharp.push(before && angleBetween(endDirection(before), startDirection(c)) > SHARP_TURN ? 1 : 0);
    const steps = stepsFor(c, interpolation);
    for (let step = 1; step <= steps; step += 1) {
      points.push(...bezierAt(c, step / (steps + 1)));
      sharp.push(0);
    }
  }
  if (!spline.closed) {
    points.push(...spline.knots.at(-1)!.point);
    sharp.push(0);
  }
  starts.push(points.length / 3);
  return { spline: index, closed: spline.closed, points: new Float32Array(points), sharp: Uint8Array.from(sharp), starts: Uint32Array.from(starts) };
}

/** Every spline of the shape with two knots or more, as polylines. */
export function shapePolylines(shape: Shape, interpolation: Interpolation): Polyline[] {
  return shape.splines.flatMap((spline, index) => splinePolyline(spline, index, interpolation) ?? []);
}

/** Every polyline as separate line segments, x, y, z of both ends each, for drawing and picking lines. */
export function linePairs(lines: readonly Polyline[]): Float32Array {
  let total = 0;
  for (const line of lines) total += (line.points.length / 3 - (line.closed ? 0 : 1)) * 6;
  const out = new Float32Array(total);
  let at = 0;
  for (const { points, closed } of lines) {
    const count = points.length / 3;
    for (let index = 0; index < count - (closed ? 0 : 1); index += 1) {
      const next = (index + 1) % count;
      out.set(points.subarray(index * 3, index * 3 + 3), at);
      out.set(points.subarray(next * 3, next * 3 + 3), at + 3);
      at += 6;
    }
  }
  return out;
}

export interface Box { readonly min: [number, number, number]; readonly max: [number, number, number] }

/** The box round the polylines; undefined when there are none. */
export function linesBounds(lines: readonly Polyline[]): Box | undefined {
  const min: [number, number, number] = [Infinity, Infinity, Infinity];
  const max: [number, number, number] = [-Infinity, -Infinity, -Infinity];
  for (const { points } of lines) {
    for (let index = 0; index < points.length; index += 3) {
      for (let axis = 0; axis < 3; axis += 1) {
        const value = points[index + axis]!;
        if (value < min[axis]!) min[axis] = value;
        if (value > max[axis]!) max[axis] = value;
      }
    }
  }
  return min[0] === Infinity ? undefined : { min, max };
}

/** The shape moved by `matrix`: knots as points, handles as directions, so a mirror keeps the curves. */
export function transformShape(shape: Shape, matrix: Matrix4): Shape {
  const linear = new Matrix3().setFromMatrix4(matrix);
  const point = new Vector3();
  const place = (value: Vec3): Vec3 => point.set(...value).applyMatrix4(matrix).toArray() as unknown as Vec3;
  const turn = (value: Vec3): Vec3 => point.set(...value).applyMatrix3(linear).toArray() as unknown as Vec3;
  return {
    splines: shape.splines.map((spline) => ({
      closed: spline.closed,
      knots: spline.knots.map((knot) => makeKnot(knot.type, place(knot.point), turn(knot.in), turn(knot.out))),
    })),
  };
}

/** The same spline drawn the other way round: knots reversed, handles swapped. */
export function reverseSpline(spline: Spline): Spline {
  return { closed: spline.closed, knots: [...spline.knots].reverse().map((knot) => makeKnot(knot.type, knot.point, knot.out, knot.in)) };
}

/** Knots are numbered through the shape: the first spline's from 0, then on into the next spline. */
export function splineStarts(shape: Shape): number[] {
  const starts = [0];
  for (const spline of shape.splines) starts.push(starts.at(-1)! + spline.knots.length);
  return starts;
}

export const knotCount = (shape: Shape) => shape.splines.reduce((total, spline) => total + spline.knots.length, 0);

/** The spline and knot a shape-wide knot number names; undefined past the last knot. */
export function locateKnot(shape: Shape, index: number): { readonly spline: number; readonly knot: number } | undefined {
  let start = 0;
  for (let spline = 0; spline < shape.splines.length; spline += 1) {
    const count = shape.splines[spline]!.knots.length;
    if (index < start + count) return index >= start ? { spline, knot: index - start } : undefined;
    start += count;
  }
  return undefined;
}
