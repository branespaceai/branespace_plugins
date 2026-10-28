/**
 * Picking an editable spline's sub-objects: knots, and the handles of the selected Bezier knots, near the
 * pointer; segments and splines by their lines; and regions. Segments are named by the knot they leave.
 */
import { Vector3, type Matrix4, type Vector2 } from "three";
import { baseShape } from "../document/evaluate";
import type { SplineNode } from "../document/nodes";
import type { SplineLevel } from "../geometry/shapes/editing";
import { locateKnot, segmentCount, splineStarts, type Vec3 } from "../geometry/shapes/spline";
import { toScreen, type ViewCamera } from "../viewports/camera";
import { segmentCrossesBox, segmentDistance, type Region } from "./picking";
import { EDGE_TOLERANCE, VERTEX_TOLERANCE, type SubPointer } from "./subobjects";

export interface SegmentRun {
  /** The knot the segment leaves, numbered through the shape, and its spline. */
  readonly knot: number;
  readonly spline: number;
  /** x, y, z of the points along it, both ends included. */
  readonly points: Float32Array;
}

const runs = new WeakMap<object, readonly SegmentRun[]>();
/** Each segment of the editable spline as the points of its polyline. */
export function segmentRuns(node: SplineNode): readonly SegmentRun[] {
  const { lines } = baseShape(node);
  let found = runs.get(lines);
  if (found) return found;
  const starts = splineStarts(node.shape);
  const out: SegmentRun[] = [];
  for (const line of lines) {
    const count = line.points.length / 3;
    for (let segment = 0; segment + 1 < line.starts.length; segment += 1) {
      const from = line.starts[segment]!, to = line.starts[segment + 1]!;
      // A closed line's last segment runs on round to its first point.
      const end = to === count && line.closed ? 0 : to;
      const points = new Float32Array((to - from + 1) * 3);
      points.set(line.points.subarray(from * 3, to * 3));
      points.set(line.points.subarray(end * 3, end * 3 + 3), (to - from) * 3);
      out.push({ knot: starts[line.spline]! + segment, spline: line.spline, points });
    }
  }
  found = out;
  runs.set(lines, found);
  return found;
}

function screenOf(camera: ViewCamera, size: Vector2, matrix: Matrix4) {
  const world = new Vector3();
  return (x: number, y: number, z: number) => toScreen(camera, world.set(x, y, z).applyMatrix4(matrix), size);
}

/** How far the pointer is from a run on screen. */
function runDistance(run: SegmentRun, project: ReturnType<typeof screenOf>, point: Vector2): number {
  let best = Infinity;
  let last = project(run.points[0]!, run.points[1]!, run.points[2]!);
  for (let index = 3; index < run.points.length; index += 3) {
    const next = project(run.points[index]!, run.points[index + 1]!, run.points[index + 2]!);
    if (last && next) best = Math.min(best, segmentDistance(point, last, next));
    last = next;
  }
  return best;
}

/** Each knot by its number, with where it stands in the spline's own space. */
function knotsOf(node: SplineNode): { knot: number; point: Vec3 }[] {
  const starts = splineStarts(node.shape);
  return node.shape.splines.flatMap((spline, index) => spline.knots.map((knot, at) => ({ knot: starts[index]! + at, point: knot.point })));
}

/** What a click names: the nearest knot, or the segment or spline whose line is nearest, within reach. */
export function pickSplineItems(node: SplineNode, level: SplineLevel, pointer: SubPointer, matrix: Matrix4): number[] {
  const project = screenOf(pointer.camera, pointer.size, matrix);
  if (level === "vertex") {
    let best: { knot: number; distance: number } | undefined;
    for (const { knot, point } of knotsOf(node)) {
      const at = project(...point);
      const distance = at ? at.distanceTo(pointer.point) : Infinity;
      if (distance <= VERTEX_TOLERANCE && (!best || distance < best.distance)) best = { knot, distance };
    }
    return best ? [best.knot] : [];
  }
  let best: { run: SegmentRun; distance: number } | undefined;
  for (const run of segmentRuns(node)) {
    const distance = runDistance(run, project, pointer.point);
    if (distance <= EDGE_TOLERANCE && (!best || distance < best.distance)) best = { run, distance };
  }
  return best ? [level === "segment" ? best.run.knot : best.run.spline] : [];
}

/** What a region takes in: knots inside it, and the segments or splines whose lines reach into it. */
export function regionSplineItems(node: SplineNode, level: SplineLevel, camera: ViewCamera, size: Vector2, region: Region, matrix: Matrix4): number[] {
  const box = { x0: Math.min(region.x0, region.x1), y0: Math.min(region.y0, region.y1), x1: Math.max(region.x0, region.x1), y1: Math.max(region.y0, region.y1) };
  const project = screenOf(camera, size, matrix);
  const inside = (at: Vector2 | undefined) => at !== undefined && at.x >= box.x0 && at.x <= box.x1 && at.y >= box.y0 && at.y <= box.y1;
  if (level === "vertex") return knotsOf(node).flatMap(({ knot, point }) => (inside(project(...point)) ? [knot] : []));
  const hits = new Set<number>();
  for (const run of segmentRuns(node)) {
    let last = project(run.points[0]!, run.points[1]!, run.points[2]!);
    let reached = inside(last);
    for (let index = 3; !reached && index < run.points.length; index += 3) {
      const next = project(run.points[index]!, run.points[index + 1]!, run.points[index + 2]!);
      reached = inside(next) || (last !== undefined && next !== undefined && segmentCrossesBox(last, next, box));
      last = next;
    }
    if (reached) hits.add(level === "segment" ? run.knot : run.spline);
  }
  return [...hits];
}

export interface HandleHit { readonly knot: number; readonly side: "in" | "out" }

/** The handle end under the pointer, among the selected knots that keep their own handles. */
export function handleAt(node: SplineNode, knots: Iterable<number>, pointer: SubPointer, matrix: Matrix4): HandleHit | undefined {
  const project = screenOf(pointer.camera, pointer.size, matrix);
  let best: (HandleHit & { distance: number }) | undefined;
  for (const knot of knots) {
    const at = locateKnot(node.shape, knot);
    const item = at && node.shape.splines[at.spline]!.knots[at.knot]!;
    if (!item || (item.type !== "bezier" && item.type !== "bezier_corner")) continue;
    for (const side of ["in", "out"] as const) {
      const handle = item[side];
      if (handle[0] === 0 && handle[1] === 0 && handle[2] === 0) continue;
      const end = project(item.point[0] + handle[0], item.point[1] + handle[1], item.point[2] + handle[2]);
      const distance = end ? end.distanceTo(pointer.point) : Infinity;
      if (distance <= VERTEX_TOLERANCE && (!best || distance < best.distance)) best = { knot, side, distance };
    }
  }
  return best && { knot: best.knot, side: best.side };
}

/** Where the segment leaving `knot` passes nearest the pointer, as its curve parameter from 0 to 1, for Refine. */
export function segmentParameterAt(node: SplineNode, knot: number, pointer: SubPointer, matrix: Matrix4): number | undefined {
  const run = segmentRuns(node).find((item) => item.knot === knot);
  const at = locateKnot(node.shape, knot);
  if (!run || !at || at.knot >= segmentCount(node.shape.splines[at.spline]!)) return undefined;
  const project = screenOf(pointer.camera, pointer.size, matrix);
  const steps = run.points.length / 3 - 1;
  let best: { t: number; distance: number } | undefined;
  let last = project(run.points[0]!, run.points[1]!, run.points[2]!);
  for (let index = 1; index <= steps; index += 1) {
    const next = project(run.points[index * 3]!, run.points[index * 3 + 1]!, run.points[index * 3 + 2]!);
    if (last && next) {
      const dx = next.x - last.x, dy = next.y - last.y, length = dx * dx + dy * dy;
      const along = length === 0 ? 0 : Math.max(0, Math.min(1, ((pointer.point.x - last.x) * dx + (pointer.point.y - last.y) * dy) / length));
      const distance = Math.hypot(pointer.point.x - (last.x + dx * along), pointer.point.y - (last.y + dy * along));
      // Points along the run are even steps of the curve parameter.
      if (!best || distance < best.distance) best = { t: (index - 1 + along) / steps, distance };
    }
    last = next;
  }
  return best && best.distance <= EDGE_TOLERANCE ? best.t : undefined;
}
