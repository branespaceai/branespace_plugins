/**
 * Which object a click hits and which objects a selection rectangle touches. Shaded viewports hit
 * surfaces; wireframe viewports hit wires within a few pixels, as only the wires are drawn there.
 */
import { Matrix3, Matrix4, Vector2, Vector3, type Ray } from "three";
import type { Scene } from "../document/scene";
import { meshBounds, triangulateCorners, uniqueEdges, type PolyMesh } from "../geometry/mesh/polymesh";
import { primitiveMesh } from "../geometry/objects/primitives";
import { transformMatrix } from "../document/transforms";
import { toScreen, type ViewCamera } from "../viewports/camera";

export interface Pickable { readonly id: string; readonly mesh: PolyMesh; readonly matrix: Matrix4 }
export interface Region { readonly x0: number; readonly y0: number; readonly x1: number; readonly y1: number }

/** Pixels between the pointer and a wire that still count as a hit. */
export const WIRE_TOLERANCE = 4;

const triangles = new WeakMap<PolyMesh, Uint32Array>();
const edges = new WeakMap<PolyMesh, Uint32Array>();
const boxes = new WeakMap<PolyMesh, ReturnType<typeof meshBounds>>();
const cached = <T>(map: WeakMap<PolyMesh, T>, mesh: PolyMesh, make: (mesh: PolyMesh) => T): T => {
  let value = map.get(mesh);
  if (value === undefined) { value = make(mesh); map.set(mesh, value); }
  return value;
};

/** Objects that can be picked: shown, not frozen, of a kind this release knows. */
export function pickables(scene: Scene): Pickable[] {
  return scene.nodes.flatMap((node) => node.type === "primitive" && !node.hidden && !node.frozen
    ? [{ id: node.id, mesh: primitiveMesh(node.kind, node.params), matrix: transformMatrix(node.transform) }]
    : []);
}

/**
 * The object whose surface the ray meets first. Orthographic views show everything along the ray's line,
 * so `line` also accepts hits behind the ray's origin.
 */
export function pickSurface(items: readonly Pickable[], ray: Ray, line: boolean): string | undefined {
  let best = Infinity;
  let hit: string | undefined;
  const inverse = new Matrix4();
  const linear = new Matrix3();
  const origin = new Vector3();
  const direction = new Vector3();
  for (const item of items) {
    inverse.copy(item.matrix).invert();
    // Unnormalised, so a distance along the object-space ray equals the distance along the world ray.
    origin.copy(ray.origin).applyMatrix4(inverse);
    direction.copy(ray.direction).applyMatrix3(linear.setFromMatrix4(inverse));
    const t = nearestTriangle(item.mesh, origin, direction, line);
    if (t !== undefined && t < best) { best = t; hit = item.id; }
  }
  return hit;
}

/** The object with a wire nearest the pointer within the tolerance; on a tie, the one nearer the viewer. */
export function pickWire(items: readonly Pickable[], camera: ViewCamera, size: Vector2, pointer: Vector2, tolerance = WIRE_TOLERANCE): string | undefined {
  let best: { id: string; distance: number; depth: number } | undefined;
  for (const item of items) {
    const screen = projectVertices(item, camera, size);
    const pairs = cached(edges, item.mesh, uniqueEdges);
    let distance = Infinity;
    let depth = Infinity;
    for (let index = 0; index < pairs.length; index += 2) {
      const a = screen[pairs[index]!], b = screen[pairs[index + 1]!];
      if (!a || !b) continue;
      const near = segmentDistance(pointer, a, b);
      if (near < distance) { distance = near; depth = Math.min(a.depth, b.depth); }
    }
    if (distance > tolerance) continue;
    // Wires within half a pixel of each other are a tie, which the object nearer the viewer wins.
    if (!best || distance < best.distance - 0.5 || (Math.abs(distance - best.distance) <= 0.5 && depth < best.depth)) {
      best = { id: item.id, distance, depth };
    }
  }
  return best?.id;
}

/** Objects with a vertex or a wire inside the region (a crossing selection). */
export function pickRegion(items: readonly Pickable[], camera: ViewCamera, size: Vector2, region: Region): string[] {
  const box = { x0: Math.min(region.x0, region.x1), y0: Math.min(region.y0, region.y1), x1: Math.max(region.x0, region.x1), y1: Math.max(region.y0, region.y1) };
  const inside = (point: Vector2) => point.x >= box.x0 && point.x <= box.x1 && point.y >= box.y0 && point.y <= box.y1;
  return items.filter((item) => {
    const screen = projectVertices(item, camera, size);
    if (screen.some((point) => point !== undefined && inside(point))) return true;
    const pairs = cached(edges, item.mesh, uniqueEdges);
    for (let index = 0; index < pairs.length; index += 2) {
      const a = screen[pairs[index]!], b = screen[pairs[index + 1]!];
      if (a && b && segmentCrossesBox(a, b, box)) return true;
    }
    return false;
  }).map((item) => item.id);
}

type ScreenPoint = Vector2 & { depth: number };

function projectVertices(item: Pickable, camera: ViewCamera, size: Vector2): (ScreenPoint | undefined)[] {
  const { positions } = item.mesh;
  const world = new Vector3();
  const out: (ScreenPoint | undefined)[] = [];
  for (let index = 0; index < positions.length; index += 3) {
    world.set(positions[index]!, positions[index + 1]!, positions[index + 2]!).applyMatrix4(item.matrix);
    const point = toScreen(camera, world, size) as ScreenPoint | undefined;
    if (point) point.depth = world.distanceToSquared(camera.position);
    out.push(point);
  }
  return out;
}

/** Nearest double-sided triangle hit (Moller-Trumbore), or undefined. */
function nearestTriangle(mesh: PolyMesh, origin: Vector3, direction: Vector3, line: boolean): number | undefined {
  // A box check first: most objects are nowhere near the pointer.
  if (!rayMeetsBox(mesh, origin, direction, line)) return undefined;
  const corners = cached(triangles, mesh, triangulateCorners);
  const { positions: p, faceVertices } = mesh;
  let best: number | undefined;
  for (let index = 0; index < corners.length; index += 3) {
    const a = faceVertices[corners[index]!]! * 3, b = faceVertices[corners[index + 1]!]! * 3, c = faceVertices[corners[index + 2]!]! * 3;
    const e1x = p[b]! - p[a]!, e1y = p[b + 1]! - p[a + 1]!, e1z = p[b + 2]! - p[a + 2]!;
    const e2x = p[c]! - p[a]!, e2y = p[c + 1]! - p[a + 1]!, e2z = p[c + 2]! - p[a + 2]!;
    const px = direction.y * e2z - direction.z * e2y, py = direction.z * e2x - direction.x * e2z, pz = direction.x * e2y - direction.y * e2x;
    const det = e1x * px + e1y * py + e1z * pz;
    if (Math.abs(det) < 1e-12) continue;
    const inv = 1 / det;
    const tx = origin.x - p[a]!, ty = origin.y - p[a + 1]!, tz = origin.z - p[a + 2]!;
    const u = (tx * px + ty * py + tz * pz) * inv;
    if (u < 0 || u > 1) continue;
    const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x;
    const v = (direction.x * qx + direction.y * qy + direction.z * qz) * inv;
    if (v < 0 || u + v > 1) continue;
    const t = (e2x * qx + e2y * qy + e2z * qz) * inv;
    if ((line || t > 0) && (best === undefined || t < best)) best = t;
  }
  return best;
}

function rayMeetsBox(mesh: PolyMesh, origin: Vector3, direction: Vector3, line: boolean): boolean {
  const { min, max } = cached(boxes, mesh, meshBounds);
  let near = line ? -Infinity : 0;
  let far = Infinity;
  const o = [origin.x, origin.y, origin.z], d = [direction.x, direction.y, direction.z];
  for (let axis = 0; axis < 3; axis += 1) {
    const pad = (max[axis]! - min[axis]!) * 1e-6 + 1e-9;
    if (Math.abs(d[axis]!) < 1e-15) {
      if (o[axis]! < min[axis]! - pad || o[axis]! > max[axis]! + pad) return false;
      continue;
    }
    let t0 = (min[axis]! - pad - o[axis]!) / d[axis]!, t1 = (max[axis]! + pad - o[axis]!) / d[axis]!;
    if (t0 > t1) [t0, t1] = [t1, t0];
    near = Math.max(near, t0);
    far = Math.min(far, t1);
    if (near > far) return false;
  }
  return true;
}

function segmentDistance(point: Vector2, a: Vector2, b: Vector2): number {
  const dx = b.x - a.x, dy = b.y - a.y;
  const length = dx * dx + dy * dy;
  const t = length === 0 ? 0 : Math.max(0, Math.min(1, ((point.x - a.x) * dx + (point.y - a.y) * dy) / length));
  return Math.hypot(point.x - (a.x + t * dx), point.y - (a.y + t * dy));
}

/** Liang-Barsky: whether any part of the segment lies inside the box. */
function segmentCrossesBox(a: Vector2, b: Vector2, box: Region): boolean {
  let t0 = 0, t1 = 1;
  const dx = b.x - a.x, dy = b.y - a.y;
  for (const [p, q] of [[-dx, a.x - box.x0], [dx, box.x1 - a.x], [-dy, a.y - box.y0], [dy, box.y1 - a.y]] as const) {
    if (p === 0) { if (q < 0) return false; continue; }
    const r = q / p;
    if (p < 0) { if (r > t1) return false; t0 = Math.max(t0, r); }
    else { if (r < t0) return false; t1 = Math.min(t1, r); }
  }
  return t0 <= t1;
}
