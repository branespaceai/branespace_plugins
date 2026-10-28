/**
 * Closed outlines as the faces that fill them, the classic way: an outline inside an odd number of others is a
 * hole in the one around it. Each filled region becomes one polygon wound anticlockwise seen from +Z, with its
 * holes joined to its outline by a bridge, so the wireframe shows outlines rather than a triangulation. A region
 * whose holes cannot be bridged falls back to triangles.
 */
import { ShapeUtils, Vector2 } from "three";

/** A corner of a filled region: the outline it lies on and the point's index along that outline. */
export type RingPoint = readonly [ring: number, point: number];
/** An outline: x and y of each point, in order round it. */
export type Ring = readonly (readonly [number, number])[];

function signedArea(ring: Ring): number {
  let area = 0;
  for (let index = 0, last = ring.length - 1; index < ring.length; last = index, index += 1) area += ring[last]![0] * ring[index]![1] - ring[index]![0] * ring[last]![1];
  return area / 2;
}

/** Even-odd: whether the point lies inside the ring. */
function inside(point: readonly [number, number], ring: Ring): boolean {
  let hit = false;
  for (let index = 0, last = ring.length - 1; index < ring.length; last = index, index += 1) {
    const [ax, ay] = ring[last]!, [bx, by] = ring[index]!;
    if ((ay > point[1]) !== (by > point[1]) && point[0] < ax + ((point[1] - ay) * (bx - ax)) / (by - ay)) hit = !hit;
  }
  return hit;
}

interface Roles {
  readonly areas: readonly number[];
  readonly outlines: readonly number[];
  /** Each outline's holes, by ring. */
  readonly holes: ReadonlyMap<number, readonly number[]>;
  readonly hole: readonly boolean[];
}

/**
 * Whether each ring runs against the way filling wants it, outlines anticlockwise and holes clockwise, so the
 * walls an extrusion builds on it face away from what it fills; rings with no area never do.
 */
export function ringsReversed(rings: readonly Ring[]): boolean[] {
  const { areas, hole } = roles(rings);
  return rings.map((_, index) => areas[index] !== 0 && (areas[index]! > 0) === hole[index]);
}

/** The polygons that fill the rings, each as ring points wound anticlockwise; rings with no area fill nothing. */
export function fillRings(rings: readonly Ring[]): RingPoint[][] {
  const { areas, outlines, holes } = roles(rings);
  const wound = (ring: number, anticlockwise: boolean): RingPoint[] => {
    const points = rings[ring]!.map((_, point): RingPoint => [ring, point]);
    return (areas[ring]! > 0) === anticlockwise ? points : points.reverse();
  };
  const coordinates = (point: RingPoint) => rings[point[0]]![point[1]]!;
  return outlines.flatMap((outline) => {
    const inner = (holes.get(outline) ?? []).map((hole) => wound(hole, false));
    // Holes reaching furthest right are joined first, as each bridge runs to the right of its hole.
    inner.sort((a, b) => maxX(b, coordinates) - maxX(a, coordinates));
    let polygon: RingPoint[] | undefined = wound(outline, true);
    for (const hole of inner) polygon = polygon && bridge(polygon, hole, coordinates);
    return polygon ? [polygon] : triangles(wound(outline, true), inner, coordinates);
  });
}

function roles(rings: readonly Ring[]): Roles {
  const areas = rings.map((ring) => {
    const area = ring.length >= 3 ? signedArea(ring) : 0;
    return Math.abs(area) > 1e-12 ? area : 0;
  });
  const used = areas.map((area) => area !== 0);
  const boxes = rings.map((ring) => {
    const xs = ring.map((point) => point[0]), ys = ring.map((point) => point[1]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] as const;
  });
  const contains = (outer: number, inner: number) => {
    const ring = rings[inner]!;
    const [ix0, iy0, ix1, iy1] = boxes[inner]!, [ox0, oy0, ox1, oy1] = boxes[outer]!;
    if (ix0 < ox0 - 1e-9 || iy0 < oy0 - 1e-9 || ix1 > ox1 + 1e-9 || iy1 > oy1 + 1e-9) return false;
    // A point on the other outline itself tells nothing; the first one clear of it decides.
    for (const point of ring) if (!touches(point, rings[outer]!)) return inside(point, rings[outer]!);
    return false;
  };
  const around = rings.map((_, index) => (used[index] ? rings.flatMap((__, other) => (other !== index && used[other] && contains(other, index) ? [other] : [])) : []));
  const holes = new Map<number, number[]>();
  const outlines: number[] = [];
  const hole = rings.map(() => false);
  for (let index = 0; index < rings.length; index += 1) {
    if (!used[index]) continue;
    const depth = around[index]!.length;
    if (depth % 2 === 0) { outlines.push(index); continue; }
    hole[index] = true;
    // A hole belongs to the smallest outline around it one level up.
    const parents = around[index]!.filter((other) => around[other]!.length === depth - 1);
    const parent = parents.sort((a, b) => Math.abs(areas[a]!) - Math.abs(areas[b]!))[0];
    if (parent !== undefined) holes.set(parent, [...(holes.get(parent) ?? []), index]);
  }
  return { areas, outlines, holes, hole };
}

function touches(point: readonly [number, number], ring: Ring): boolean {
  for (let index = 0, last = ring.length - 1; index < ring.length; last = index, index += 1) {
    const [ax, ay] = ring[last]!, [bx, by] = ring[index]!;
    const dx = bx - ax, dy = by - ay, length = dx * dx + dy * dy;
    const t = length === 0 ? 0 : Math.max(0, Math.min(1, ((point[0] - ax) * dx + (point[1] - ay) * dy) / length));
    if (Math.hypot(point[0] - (ax + dx * t), point[1] - (ay + dy * t)) < 1e-9) return true;
  }
  return false;
}

const maxX = (points: readonly RingPoint[], coordinates: (point: RingPoint) => readonly [number, number]) => Math.max(...points.map((point) => coordinates(point)[0]));

/**
 * Joins a hole (wound clockwise) to the polygon round it by a bridge from the hole's rightmost point to a point of
 * the polygon it can see, as in Eberly's ear clipping notes; undefined when no such point is found.
 */
function bridge(polygon: RingPoint[], hole: readonly RingPoint[], coordinates: (point: RingPoint) => readonly [number, number]): RingPoint[] | undefined {
  let start = 0;
  hole.forEach((point, index) => { if (coordinates(point)[0] > coordinates(hole[start]!)[0]) start = index; });
  const [mx, my] = coordinates(hole[start]!);
  let best: { x: number; edge: number } | undefined;
  for (let edge = 0; edge < polygon.length; edge += 1) {
    const [ax, ay] = coordinates(polygon[edge]!), [bx, by] = coordinates(polygon[(edge + 1) % polygon.length]!);
    if ((ay > my) === (by > my)) continue;
    const x = ax + ((my - ay) * (bx - ax)) / (by - ay);
    if (x >= mx && (!best || x < best.x)) best = { x, edge };
  }
  if (!best) return undefined;
  const a = best.edge, b = (best.edge + 1) % polygon.length;
  let target = coordinates(polygon[a]!)[0] > coordinates(polygon[b]!)[0] ? a : b;
  // A reflex corner inside the triangle from the hole to the hit point to the candidate would block the view: the one
  // at the smallest angle from the ray is visible instead.
  const [px, py] = coordinates(polygon[target]!);
  let angle = Infinity;
  for (let index = 0; index < polygon.length; index += 1) {
    if (index === target) continue;
    const [vx, vy] = coordinates(polygon[index]!);
    if (!inTriangle(vx, vy, mx, my, best.x, my, px, py) || !reflex(polygon, index, coordinates)) continue;
    const turn = Math.atan2(Math.abs(vy - my), vx - mx);
    if (turn < angle) { angle = turn; target = index; }
  }
  return [...polygon.slice(0, target + 1), ...hole.slice(start), ...hole.slice(0, start), hole[start]!, polygon[target]!, ...polygon.slice(target + 1)];
}

function reflex(polygon: readonly RingPoint[], index: number, coordinates: (point: RingPoint) => readonly [number, number]): boolean {
  const [ax, ay] = coordinates(polygon[(index + polygon.length - 1) % polygon.length]!);
  const [bx, by] = coordinates(polygon[index]!);
  const [cx, cy] = coordinates(polygon[(index + 1) % polygon.length]!);
  return (bx - ax) * (cy - by) - (by - ay) * (cx - bx) < 0;
}

function inTriangle(x: number, y: number, ax: number, ay: number, bx: number, by: number, cx: number, cy: number): boolean {
  const d1 = (x - bx) * (ay - by) - (ax - bx) * (y - by);
  const d2 = (x - cx) * (by - cy) - (bx - cx) * (y - cy);
  const d3 = (x - ax) * (cy - ay) - (cx - ax) * (y - ay);
  return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
}

/** The region as anticlockwise triangles, for outlines whose holes found no bridge. */
function triangles(outline: readonly RingPoint[], holes: readonly (readonly RingPoint[])[], coordinates: (point: RingPoint) => readonly [number, number]): RingPoint[][] {
  const vector = (point: RingPoint) => new Vector2(...coordinates(point));
  const outlineVectors = outline.map(vector), holeVectors = holes.map((hole) => hole.map(vector));
  // The triangulation drops a closing point that repeats the first, so the points are listed as it kept them.
  const faces = ShapeUtils.triangulateShape(outlineVectors, holeVectors);
  const all = [outline.slice(0, outlineVectors.length), ...holes.map((hole, index) => hole.slice(0, holeVectors[index]!.length))].flat();
  return faces.map((corners) => {
    const [a, b, c] = corners.map((index) => all[index]!) as [RingPoint, RingPoint, RingPoint];
    const [ax, ay] = coordinates(a), [bx, by] = coordinates(b), [cx, cy] = coordinates(c);
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) >= 0 ? [a, b, c] : [a, c, b];
  });
}
