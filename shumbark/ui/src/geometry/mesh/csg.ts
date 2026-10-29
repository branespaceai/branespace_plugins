/**
 * Booleans of closed meshes by binary space partitioning, the classic way: each mesh's faces build a tree of the
 * planes they lie in; clipping one mesh's faces by the other's tree keeps what lies outside it, and turning trees
 * inside out makes union, subtraction and intersection of the same two steps. Faces keep their smoothing groups;
 * the result's corners are welded where they meet again, and the pieces each face was split into are joined
 * back into one face where they still meet, so the wireframe shows faces rather than the partition. The meshes
 * should be closed: open ones give open results.
 */
import { choice, type ParamSpec } from "../objects/params";
import { materialId, type PolyMesh } from "./polymesh";

export type BooleanOperation = "union" | "intersection" | "subtraction_ab" | "subtraction_ba";
/** A boolean's one parameter, as the classic Boolean named its operations. */
export const BOOLEAN_PARAMS: readonly ParamSpec[] = [choice("operation", "Operation", [
  ["union", "Union"], ["intersection", "Intersection"], ["subtraction_ab", "Subtraction (A-B)"], ["subtraction_ba", "Subtraction (B-A)"],
], "subtraction_ab")];
/** At most this many faces each, so the trees (and the recursion through them) stay small. */
export const MAX_BOOLEAN_FACES = 5000;

type Point = readonly [number, number, number];
interface Plane { readonly normal: Point; readonly w: number }
/** `source` names the face a polygon was split from: its pieces are joined again at the end. */
interface Polygon { readonly points: readonly Point[]; readonly plane: Plane; readonly smoothing: number; readonly material: number; readonly source: number }

const EPSILON = 1e-5;
const dot = (a: Point, b: Point) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const lerp = (a: Point, b: Point, t: number): Point => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

/** The plane a polygon lies in, by Newell's sum (robust for faces that are nearly flat); undefined when degenerate. */
function planeOf(points: readonly Point[]): Plane | undefined {
  let x = 0, y = 0, z = 0;
  for (let index = 0; index < points.length; index += 1) {
    const a = points[index]!, b = points[(index + 1) % points.length]!;
    x += (a[1] - b[1]) * (a[2] + b[2]); y += (a[2] - b[2]) * (a[0] + b[0]); z += (a[0] - b[0]) * (a[1] + b[1]);
  }
  const length = Math.hypot(x, y, z);
  if (length < 1e-12) return undefined;
  const normal: Point = [x / length, y / length, z / length];
  return { normal, w: dot(normal, points[0]!) };
}

const flipped = (polygon: Polygon): Polygon => ({
  points: [...polygon.points].reverse(), plane: { normal: [-polygon.plane.normal[0], -polygon.plane.normal[1], -polygon.plane.normal[2]], w: -polygon.plane.w }, smoothing: polygon.smoothing, material: polygon.material, source: polygon.source,
});

const COPLANAR = 0, FRONT = 1, BACK = 2, SPANNING = 3;

/** Sorts `polygon` by `plane`: into the coplanar lists by which way it faces, or front and back, split if it spans. */
function split(plane: Plane, polygon: Polygon, coplanarFront: Polygon[], coplanarBack: Polygon[], front: Polygon[], back: Polygon[]): void {
  let kind = 0;
  const types = polygon.points.map((point) => {
    const distance = dot(plane.normal, point) - plane.w;
    const type = distance < -EPSILON ? BACK : distance > EPSILON ? FRONT : COPLANAR;
    kind |= type;
    return type;
  });
  if (kind === COPLANAR) (dot(plane.normal, polygon.plane.normal) > 0 ? coplanarFront : coplanarBack).push(polygon);
  else if (kind === FRONT) front.push(polygon);
  else if (kind === BACK) back.push(polygon);
  else {
    const f: Point[] = [], b: Point[] = [];
    const count = polygon.points.length;
    for (let index = 0; index < count; index += 1) {
      const j = (index + 1) % count;
      const ti = types[index]!, tj = types[j]!, vi = polygon.points[index]!, vj = polygon.points[j]!;
      if (ti !== BACK) f.push(vi);
      if (ti !== FRONT) b.push(vi);
      if ((ti | tj) === SPANNING) {
        const t = (plane.w - dot(plane.normal, vi)) / dot(plane.normal, [vj[0] - vi[0], vj[1] - vi[1], vj[2] - vi[2]]);
        const point = lerp(vi, vj, t);
        f.push(point);
        b.push(point);
      }
    }
    if (f.length >= 3) front.push({ ...polygon, points: f });
    if (b.length >= 3) back.push({ ...polygon, points: b });
  }
}

/** A node of the tree: the plane it splits by, the polygons in that plane, and what lies in front and behind. */
class Partition {
  plane: Plane | undefined;
  front: Partition | undefined;
  back: Partition | undefined;
  polygons: Polygon[] = [];

  constructor(polygons?: readonly Polygon[]) { if (polygons) this.build(polygons); }

  invert(): void {
    this.polygons = this.polygons.map(flipped);
    if (this.plane) this.plane = { normal: [-this.plane.normal[0], -this.plane.normal[1], -this.plane.normal[2]], w: -this.plane.w };
    this.front?.invert();
    this.back?.invert();
    [this.front, this.back] = [this.back, this.front];
  }

  /** What of `polygons` lies outside the solid this tree bounds. */
  clip(polygons: readonly Polygon[]): Polygon[] {
    if (!this.plane) return [...polygons];
    let front: Polygon[] = [], back: Polygon[] = [];
    for (const polygon of polygons) split(this.plane, polygon, front, back, front, back);
    if (this.front) front = this.front.clip(front);
    back = this.back ? this.back.clip(back) : [];
    return front.concat(back);
  }

  /** This tree's polygons with what of them lies inside `other` taken away. */
  clipTo(other: Partition): void {
    this.polygons = other.clip(this.polygons);
    this.front?.clipTo(other);
    this.back?.clipTo(other);
  }

  all(): Polygon[] {
    return [...this.polygons, ...(this.front?.all() ?? []), ...(this.back?.all() ?? [])];
  }

  build(polygons: readonly Polygon[]): void {
    if (polygons.length === 0) return;
    if (!this.plane) this.plane = polygons[0]!.plane;
    const front: Polygon[] = [], back: Polygon[] = [];
    for (const polygon of polygons) split(this.plane, polygon, this.polygons, this.polygons, front, back);
    if (front.length) (this.front ??= new Partition()).build(front);
    if (back.length) (this.back ??= new Partition()).build(back);
  }
}

/** A mesh's faces as polygons, each corner carried through `transform` (a column-major 4x4 matrix). */
export function meshPolygons(mesh: PolyMesh, transform: ArrayLike<number>): Polygon[] {
  const e = transform;
  const point = (vertex: number): Point => {
    const x = mesh.positions[vertex * 3]!, y = mesh.positions[vertex * 3 + 1]!, z = mesh.positions[vertex * 3 + 2]!;
    return [e[0]! * x + e[4]! * y + e[8]! * z + e[12]!, e[1]! * x + e[5]! * y + e[9]! * z + e[13]!, e[2]! * x + e[6]! * y + e[10]! * z + e[14]!];
  };
  const out: Polygon[] = [];
  for (let face = 0; face + 1 < mesh.faceStarts.length; face += 1) {
    const points: Point[] = [];
    for (let corner = mesh.faceStarts[face]!; corner < mesh.faceStarts[face + 1]!; corner += 1) points.push(point(mesh.faceVertices[corner]!));
    const plane = planeOf(points);
    if (plane) out.push({ points, plane, smoothing: mesh.smoothing[face] ?? 0, material: materialId(mesh, face), source: face });
  }
  return out;
}

/** The boolean of two meshes' polygons (each already in the result's space). */
export function booleanPolygons(a: readonly Polygon[], b: readonly Polygon[], operation: BooleanOperation): Polygon[] {
  // B's faces are told from A's by a negative source.
  const tagged = b.map((polygon) => ({ ...polygon, source: -1 - polygon.source }));
  const [first, second] = operation === "subtraction_ba" ? [tagged, a] : [a, tagged];
  const p = new Partition(first), q = new Partition(second);
  if (operation === "union") {
    p.clipTo(q); q.clipTo(p); q.invert(); q.clipTo(p); q.invert(); p.build(q.all());
    return p.all();
  }
  if (operation === "intersection") {
    p.invert(); q.clipTo(p); q.invert(); p.clipTo(q); q.clipTo(p); p.build(q.all()); p.invert();
    return p.all();
  }
  p.invert(); p.clipTo(q); q.clipTo(p); q.invert(); q.clipTo(p); q.invert(); p.build(q.all()); p.invert();
  return p.all();
}

/** Whether corner `c` lies on the segment from `a` to `b`, strictly between them. */
function between(a: Point, b: Point, c: Point): boolean {
  const ab: Point = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], ac: Point = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
  const length = dot(ab, ab);
  const t = dot(ab, ac) / length;
  if (t <= 1e-9 || t >= 1 - 1e-9) return false;
  const off: Point = [ac[0] - ab[0] * t, ac[1] - ab[1] * t, ac[2] - ab[2] * t];
  return dot(off, off) < EPSILON * EPSILON * 4;
}

/**
 * The pieces of one face (welded corner loops, all wound the same way) joined into as few faces as their outline
 * allows: corners of one piece lying along another's edge are put into that edge, edges two pieces share drop
 * out, and what is left is traced into loops. Pieces that would join into a face with a hole, or touch at a
 * corner only, stay as they are.
 */
function joinPieces(loops: number[][], points: readonly Point[], normal: Point): number[][] {
  if (loops.length < 2) return loops;
  const used = [...new Set(loops.flat())];
  const filled = loops.map((loop) => loop.flatMap((corner, index) => {
    const next = loop[(index + 1) % loop.length]!;
    const on = used.filter((other) => other !== corner && other !== next && between(points[corner]!, points[next]!, points[other]!));
    const from = points[corner]!;
    const distance = (vertex: number) => { const p = points[vertex]!; return (p[0] - from[0]) ** 2 + (p[1] - from[1]) ** 2 + (p[2] - from[2]) ** 2; };
    return [corner, ...on.sort((x, y) => distance(x) - distance(y))];
  }));
  const edges = new Set<string>();
  for (const loop of filled) loop.forEach((corner, index) => edges.add(`${corner},${loop[(index + 1) % loop.length]}`));
  const outgoing = new Map<number, number>();
  for (const loop of filled) {
    for (let index = 0; index < loop.length; index += 1) {
      const from = loop[index]!, to = loop[(index + 1) % loop.length]!;
      if (edges.has(`${to},${from}`)) continue;
      if (outgoing.has(from)) return loops;
      outgoing.set(from, to);
    }
  }
  const joined: number[][] = [];
  const left = new Set(outgoing.keys());
  for (const start of outgoing.keys()) {
    if (!left.has(start)) continue;
    const loop: number[] = [];
    for (let at: number | undefined = start; at !== undefined && left.has(at); at = outgoing.get(at)) { left.delete(at); loop.push(at); }
    if (outgoing.get(loop[loop.length - 1]!) !== start || loop.length < 3) return loops;
    // A loop wound against the face's normal is a hole, which a face cannot hold.
    const plane = planeOf(loop.map((corner) => points[corner]!));
    if (!plane || dot(plane.normal, normal) <= 0) return loops;
    joined.push(loop);
  }
  return joined;
}

/** Polygons as a mesh, corners within a hundred-thousandth of each other welded into one vertex. */
export function polygonsMesh(polygons: readonly Polygon[]): PolyMesh {
  const index = new Map<string, number>();
  const positions: number[] = [];
  const points: Point[] = [];
  const starts = [0], vertices: number[] = [], smoothing: number[] = [], ids: number[] = [];
  const key = (point: Point) => `${Math.round(point[0] * 1e5)},${Math.round(point[1] * 1e5)},${Math.round(point[2] * 1e5)}`;
  // The pieces of each face, by the face they came from and which way they face now.
  const pieces = new Map<string, { loops: number[][]; normal: Point; smoothing: number; material: number }>();
  for (const polygon of polygons) {
    const corners: number[] = [];
    for (const point of polygon.points) {
      const name = key(point);
      let at = index.get(name);
      if (at === undefined) { at = points.length; index.set(name, at); points.push(point); positions.push(point[0], point[1], point[2]); }
      if (corners[corners.length - 1] !== at && corners[0] !== at) corners.push(at);
    }
    if (corners.length < 3) continue;
    const group = `${polygon.source}:${polygon.plane.normal.join(",")}`;
    const known = pieces.get(group);
    if (known) known.loops.push(corners);
    else pieces.set(group, { loops: [corners], normal: polygon.plane.normal, smoothing: polygon.smoothing, material: polygon.material });
  }
  for (const { loops, normal, smoothing: group, material } of pieces.values()) {
    for (const loop of joinPieces(loops, points, normal)) {
      vertices.push(...loop);
      starts.push(vertices.length);
      smoothing.push(group);
      ids.push(material);
    }
  }
  return {
    positions: Float32Array.from(positions), faceStarts: Uint32Array.from(starts), faceVertices: Uint32Array.from(vertices), smoothing: Uint32Array.from(smoothing),
    ...(ids.some((id) => id !== 1) ? { materialIds: Uint32Array.from(ids) } : {}),
  };
}
