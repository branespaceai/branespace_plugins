/**
 * Loft: shapes swept along a path, as the classic compound object made them. Each section stands across the
 * path at its place along it (by length, 0 to 100 per cent); between two sections the cross-section blends
 * from one to the next, point by point. The Scale and Twist deformation curves size and turn it along the way.
 * The sections' closed splines cap the ends of an open path the classic way; a closed path joins its ends.
 */
import { MeshBuilder, type PolyMesh } from "../mesh/polymesh";
import { bool, count, flag, num, type ParamSpec, type ParamValues } from "../objects/params";
import { fromPolyline, pathFrames, unit, type Frame, type Point } from "./paths";
import { fillRings, ringsReversed, type Ring } from "./regions";
import { shapePolylines, type Interpolation, type Polyline, type Shape } from "./spline";

export interface LoftSection {
  /** Where along the path, from 0 to 100 per cent of its length. */
  readonly at: number;
  readonly shape: Shape;
}
/** A deformation curve: points of (per cent along the path, value) in order; between points the value runs straight. */
export type Curve = readonly (readonly [number, number])[];
export const FLAT_SCALE: Curve = [[0, 100], [100, 100]];
export const FLAT_TWIST: Curve = [[0, 0], [100, 0]];

export interface LoftOptions {
  readonly shapeSteps: number;
  readonly pathSteps: number;
  readonly optimizeShapes: boolean;
  readonly optimizePath: boolean;
  readonly adaptivePath: boolean;
  /** Sections turn to stand across the path wherever it goes; without, they keep the first section's turn. */
  readonly contour: boolean;
  /** Sections lean into a path that climbs as it turns; without, they stay upright about the path's own Z. */
  readonly banking: boolean;
  /** Sections widen at the path's corners so the loft keeps its width there. */
  readonly constantCrossSection: boolean;
  readonly capStart: boolean;
  readonly capEnd: boolean;
  readonly flip: boolean;
  readonly smoothLength: boolean;
  readonly smoothWidth: boolean;
  readonly scale?: Curve;
  readonly twist?: Curve;
}

/** The classic Skin Parameters. */
export const LOFT_PARAMS: readonly ParamSpec[] = [
  flag("cap_start", "Cap Start", true), flag("cap_end", "Cap End", true),
  count("shape_steps", "Shape Steps", 5, 0, 100), count("path_steps", "Path Steps", 5, 0, 100),
  flag("optimize_shapes", "Optimize Shapes", false), flag("optimize_path", "Optimize Path", false), flag("adaptive_path", "Adaptive Path", false),
  flag("contour", "Contour", true), flag("banking", "Banking", true), flag("constant_cross_section", "Constant Cross-Section", true),
  flag("flip", "Flip Normals", false), flag("smooth_length", "Smooth Length", true), flag("smooth_width", "Smooth Width", true),
];
/** Deformation curves of a loft, each switched on or off as the classic Deformations rollout has them. */
export interface Deformations {
  readonly scale?: { readonly on: boolean; readonly points: Curve };
  readonly twist?: { readonly on: boolean; readonly points: Curve };
}

/** What a loft's parameters and deformations ask of the mesh. */
export function loftOptions(params: ParamValues, deformations: Deformations): LoftOptions {
  return {
    shapeSteps: num(params, "shape_steps"), pathSteps: num(params, "path_steps"), optimizeShapes: bool(params, "optimize_shapes"),
    optimizePath: bool(params, "optimize_path"), adaptivePath: bool(params, "adaptive_path"), contour: bool(params, "contour"),
    banking: bool(params, "banking"), constantCrossSection: bool(params, "constant_cross_section"), capStart: bool(params, "cap_start"),
    capEnd: bool(params, "cap_end"), flip: bool(params, "flip"), smoothLength: bool(params, "smooth_length"), smoothWidth: bool(params, "smooth_width"),
    ...(deformations.scale?.on ? { scale: deformations.scale.points } : {}), ...(deformations.twist?.on ? { twist: deformations.twist.points } : {}),
  };
}

/** A curve's value at a place along the path; before its first point and after its last it holds. */
export function curveValue(curve: Curve, percent: number): number {
  if (curve.length === 0) return 0;
  if (percent <= curve[0]![0]) return curve[0]![1];
  for (let index = 1; index < curve.length; index += 1) {
    const [x1, y1] = curve[index]!, [x0, y0] = curve[index - 1]!;
    if (percent <= x1) return x1 === x0 ? y1 : y0 + ((y1 - y0) * (percent - x0)) / (x1 - x0);
  }
  return curve.at(-1)![1];
}

type Coordinates = [number, number, number][];

/** A polyline's points spaced evenly along its length: `count` of them, a closed line not repeating its first. */
function resample(points: Coordinates, closed: boolean, count: number): Coordinates {
  const all = closed ? [...points, points[0]!] : points;
  const lengths = [0];
  for (let index = 1; index < all.length; index += 1) lengths.push(lengths[index - 1]! + Math.hypot(all[index]![0] - all[index - 1]![0], all[index]![1] - all[index - 1]![1], all[index]![2] - all[index - 1]![2]));
  const total = lengths.at(-1)!;
  const out: Coordinates = [];
  let piece = 0;
  for (let index = 0; index < count; index += 1) {
    const target = (total * index) / (closed ? count : Math.max(1, count - 1));
    while (piece < all.length - 2 && lengths[piece + 1]! < target) piece += 1;
    const span = lengths[piece + 1]! - lengths[piece]!;
    const t = span > 0 ? (target - lengths[piece]!) / span : 0;
    const a = all[piece]!, b = all[piece + 1] ?? a;
    out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]);
  }
  return out;
}

const coordinatesOf = (line: Polyline): Coordinates => Array.from({ length: line.points.length / 3 }, (_, index) => [line.points[index * 3]!, line.points[index * 3 + 1]!, line.points[index * 3 + 2]!]);

/**
 * Each edge's smoothing class, 0, 1 or 2: runs between sharp points take turns at two classes, and a closed run
 * of an odd count gives its last a third, so neighbours never share a class across a corner. With `smooth`
 * off every edge is a run of its own.
 */
function runClasses(sharp: readonly boolean[], closed: boolean, edges: number, smooth: boolean): number[] {
  const breaks = smooth ? sharp : sharp.map(() => true);
  let first = 0;
  if (closed) for (let index = 0; index < edges; index += 1) if (breaks[index]) { first = index; break; }
  const runs = new Array<number>(edges).fill(0);
  let run = 0;
  for (let step = 0; step < edges; step += 1) {
    const edge = (first + step) % edges;
    if (step > 0 && breaks[edge]) run += 1;
    runs[edge] = run;
  }
  const total = run + 1;
  return runs.map((value) => (closed && total > 1 && total % 2 === 1 && value === total - 1 ? 2 : value % 2));
}

/** The loft of `sections` along `path`, with a note when it had to leave something out. */
export function loftMesh(path: Shape, sections: readonly LoftSection[], options: LoftOptions): { mesh: PolyMesh; note?: string } {
  const builder = new MeshBuilder();
  const route = shapePolylines(path, { steps: options.pathSteps, optimize: options.optimizePath, adaptive: options.adaptivePath })[0];
  const line = route && fromPolyline(route);
  if (!line) return { mesh: builder.build(), note: "The path needs a spline of two knots or more." };
  if (sections.length === 0) return { mesh: builder.build(), note: "Get a shape to loft along the path." };
  const ordered = [...sections].sort((a, b) => a.at - b.at);
  const interpolation: Interpolation = { steps: options.shapeSteps, optimize: options.optimizeShapes, adaptive: false };
  const outlines = ordered.map((section) => shapePolylines(section.shape, interpolation));
  const splines = Math.min(...outlines.map((lines) => lines.length));
  let note = splines < Math.max(...outlines.map((lines) => lines.length)) ? `The shapes have different numbers of splines; the loft uses the ${splines} they all have.` : undefined;
  if (splines === 0) return { mesh: builder.build(), note: "The shapes have no splines of two knots or more." };

  // Each spline of every section with the same number of points: as they are where they all match, else evenly along each.
  const sectionPoints = Array.from({ length: splines }, (_, spline) => {
    const lines = outlines.map((lines) => lines[spline]!);
    const closed = lines[0]!.closed;
    const counts = lines.map((item) => item.points.length / 3);
    if (lines.some((item) => item.closed !== closed)) note = note ?? "Open and closed splines cannot blend; the loft keeps to the first shape's.";
    const same = counts.every((count) => count === counts[0]) && lines.every((item) => item.closed === closed);
    const count = Math.max(...counts);
    return { closed, sharp: same ? Array.from(lines[0]!.sharp, (value) => value === 1) : new Array<boolean>(count).fill(false),
      shapes: lines.map((item) => (same ? coordinatesOf(item) : resample(coordinatesOf(item), item.closed, count))) };
  });

  // Stations: the path's points, and a station exactly where each section stands.
  const stations: { point: Point; fraction: number; sharp: boolean }[] = line.points.map((point, index) => ({ point, fraction: line.length > 0 ? line.lengths[index]! / line.length : 0, sharp: line.sharp[index] ?? false }));
  for (const section of ordered) {
    const fraction = Math.min(1, Math.max(0, section.at / 100)) * (line.closed ? 0.999999 : 1);
    if (stations.some((station) => Math.abs(station.fraction - fraction) < 1e-6)) continue;
    const after = stations.findIndex((station) => station.fraction > fraction);
    const next = after < 0 ? (line.closed ? { point: line.points[0]!, fraction: 1 } : undefined) : stations[after]!;
    const before = stations[(after < 0 ? stations.length : after) - 1]!;
    if (!next) continue;
    const t = (fraction - before.fraction) / (next.fraction - before.fraction);
    const point: Point = [0, 1, 2].map((axis) => before.point[axis]! + (next.point[axis]! - before.point[axis]!) * t) as unknown as Point;
    stations.splice(after < 0 ? stations.length : after, 0, { point, fraction, sharp: false });
  }
  const framesAlong = pathFrames(stations.map((station) => station.point), line.closed, options.banking);
  const frames: Frame[] = options.contour ? framesAlong : framesAlong.map((frame) => ({ ...framesAlong[0]!, point: frame.point }));

  const rows: number[][][] = [];
  const flat: [number, number][][][] = [];
  stations.forEach((station, index) => {
    const percent = station.fraction * 100;
    const frame = frames[index]!;
    // Between the sections either side, the cross-section blends from one to the other.
    let below = 0;
    while (below + 1 < ordered.length && ordered[below + 1]!.at <= percent) below += 1;
    const above = Math.min(ordered.length - 1, ordered[below]!.at < percent ? below + 1 : below);
    const span = ordered[above]!.at - ordered[below]!.at;
    const blend = span > 0 ? Math.min(1, Math.max(0, (percent - ordered[below]!.at) / span)) : 0;
    const size = options.scale ? curveValue(options.scale, percent) / 100 : 1;
    const turn = options.twist ? (curveValue(options.twist, percent) * Math.PI) / 180 : 0;
    const cos = Math.cos(turn), sin = Math.sin(turn);
    // At a corner of the path the cross-section widens towards the bend, so the loft keeps its width.
    let widen: { direction: [number, number]; by: number } | undefined;
    if (options.constantCrossSection && index > 0 && (index < stations.length - 1 || line.closed)) {
      const previous = stations[index - 1]!.point, next = stations[(index + 1) % stations.length]!.point;
      const into = unit([station.point[0] - previous[0], station.point[1] - previous[1], station.point[2] - previous[2]]);
      const out = unit([next[0] - station.point[0], next[1] - station.point[1], next[2] - station.point[2]]);
      const half = Math.acos(Math.max(-1, Math.min(1, into[0] * out[0] + into[1] * out[1] + into[2] * out[2]))) / 2;
      const bend = unit([out[0] - into[0], out[1] - into[1], out[2] - into[2]]);
      const across: [number, number] = [bend[0] * frame.normal[0] + bend[1] * frame.normal[1] + bend[2] * frame.normal[2], bend[0] * frame.binormal[0] + bend[1] * frame.binormal[1] + bend[2] * frame.binormal[2]];
      const length = Math.hypot(...across);
      if (half > 1e-4 && length > 1e-6) widen = { direction: [across[0] / length, across[1] / length], by: 1 / Math.max(Math.cos(half), 0.25) };
    }
    const stationRows: number[][] = [];
    const stationFlat: [number, number][][] = [];
    for (const spline of sectionPoints) {
      const a = spline.shapes[below]!, b = spline.shapes[above]!;
      const ring: number[] = [];
      const coordinates: [number, number][] = [];
      for (let point = 0; point < a.length; point += 1) {
        const p = a[point]!, q = b[point] ?? p;
        let x = (p[0] + (q[0] - p[0]) * blend) * size, y = (p[1] + (q[1] - p[1]) * blend) * size;
        const z = p[2] + (q[2] - p[2]) * blend;
        [x, y] = [x * cos - y * sin, x * sin + y * cos];
        if (widen) {
          const along = x * widen.direction[0] + y * widen.direction[1];
          x += (widen.by - 1) * along * widen.direction[0];
          y += (widen.by - 1) * along * widen.direction[1];
        }
        coordinates.push([x, y]);
        ring.push(builder.vertex(...([0, 1, 2].map((axis) => frame.point[axis]! + frame.normal[axis]! * x + frame.binormal[axis]! * y + frame.tangent[axis]! * z) as [number, number, number])));
      }
      stationRows.push(ring);
      stationFlat.push(coordinates);
    }
    rows.push(stationRows);
    flat.push(stationFlat);
  });

  // Walls face away from what the first section's closed splines fill; Flip Normals turns everything round.
  const closedRings = sectionPoints.map((spline, index) => (spline.closed ? flat[0]![index]! : undefined));
  const rings = closedRings.filter((ring): ring is [number, number][] => ring !== undefined) as Ring[];
  const reversed = ringsReversed(rings);
  let ringIndex = 0;
  const segments = line.closed ? stations.length : stations.length - 1;
  const lengthClasses = runClasses(stations.map((station) => station.sharp), line.closed, segments, options.smoothLength);
  sectionPoints.forEach((spline, index) => {
    const reverse = (spline.closed && reversed[ringIndex++]!) !== options.flip;
    const count = spline.shapes[0]!.length;
    const edges = spline.closed ? count : count - 1;
    const widthClasses = runClasses(spline.sharp, spline.closed, edges, options.smoothWidth);
    for (let row = 0; row < segments; row += 1) {
      const lower = rows[row]![index]!, upper = rows[(row + 1) % rows.length]![index]!;
      for (let edge = 0; edge < edges; edge += 1) {
        const next = (edge + 1) % count;
        const corners = [lower[edge]!, lower[next]!, upper[next]!, upper[edge]!];
        builder.face(reverse ? corners.reverse() : corners, 1 << (widthClasses[edge]! * 3 + lengthClasses[row]!));
      }
    }
  });
  if (!line.closed) {
    const capped = sectionPoints.flatMap((spline, index) => (spline.closed ? [index] : []));
    const cap = (row: number, up: boolean) => {
      const outlines = capped.map((index) => flat[row]![index]! as Ring);
      for (const polygon of fillRings(outlines)) {
        const corners = polygon.map(([ring, point]) => rows[row]![capped[ring]!]![point]!);
        builder.face(up !== options.flip ? corners : corners.reverse(), 0);
      }
    };
    // A section's anticlockwise outline faces along the path: the end cap as it is, the start cap turned round.
    if (options.capStart) cap(0, false);
    if (options.capEnd) cap(rows.length - 1, true);
  }
  return { mesh: builder.build(), ...(note ? { note } : {}) };
}
