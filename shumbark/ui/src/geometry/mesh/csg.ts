/**
 * Booleans of closed meshes by binary space partitioning, the classic way: each mesh's faces build a tree of the
 * planes they lie in; clipping one mesh's faces by the other's tree keeps what lies outside it, and turning trees
 * inside out makes union, subtraction and intersection of the same two steps. Faces keep their smoothing groups;
 * the result's corners are welded where they meet again, and the pieces each face was split into are joined
 * back into one face where they still meet, so the wireframe shows faces rather than the partition. The meshes
 * should be closed: open ones give open results. Faces that bend out of their plane go in as triangles, faces of
 * a mirrored operand are turned round, and what lies beyond the box round the other solid is not clipped at all
 * (the corners its clipped neighbours gain along their shared edges are put into its edges afterwards). A boolean
 * that would take more than a few seconds stops and says so instead.
 */
import { choice, type ParamSpec } from "../objects/params";
import { faceCount, materialId, meshBounds, triangulateCorners, type PolyMesh } from "./polymesh";

export type BooleanOperation = "union" | "intersection" | "subtraction_ab" | "subtraction_ba";
/** A boolean's one parameter, as the classic Boolean named its operations. */
export const BOOLEAN_PARAMS: readonly ParamSpec[] = [choice("operation", "Operation", [
  ["union", "Union"], ["intersection", "Intersection"], ["subtraction_ab", "Subtraction (A-B)"], ["subtraction_ba", "Subtraction (B-A)"],
], "subtraction_ab")];
/** At most this many faces each, so the trees stay small enough to work through. */
export const MAX_BOOLEAN_FACES = 5000;
/** Polygon splits a boolean may make before it stops: a few seconds of work. */
export const BOOLEAN_WORK = 20_000_000;
/** More pieces of one face than this stay as they are rather than being joined again (joining them costs too much). */
const MAX_JOINED_PIECES = 64;

type Point = readonly [number, number, number];
interface Plane { readonly normal: Point; readonly w: number }
/** `source` names the face a polygon was split from: its pieces are joined again at the end. */
interface Polygon { readonly points: readonly Point[]; readonly plane: Plane; readonly smoothing: number; readonly material: number; readonly source: number }
interface Box { readonly min: Point; readonly max: Point }
/** The splits left in a boolean's budget, shared by its two trees. */
interface Work { left: number }

/** A boolean that used up its budget. */
export class BooleanTooComplex extends Error {}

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

const flippedPlane = (plane: Plane): Plane => ({ normal: [-plane.normal[0], -plane.normal[1], -plane.normal[2]], w: -plane.w });
const flipped = (polygon: Polygon): Polygon => ({ ...polygon, points: [...polygon.points].reverse(), plane: flippedPlane(polygon.plane) });

/** The box round some polygons, `margin` larger every way; undefined for none. */
function boxOf(polygons: readonly Polygon[], margin: number): Box | undefined {
  if (polygons.length === 0) return undefined;
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  for (const polygon of polygons) for (const point of polygon.points) for (let axis = 0; axis < 3; axis += 1) {
    min[axis] = Math.min(min[axis]!, point[axis]!); max[axis] = Math.max(max[axis]!, point[axis]!);
  }
  return { min: min.map((value) => value - margin) as unknown as Point, max: max.map((value) => value + margin) as unknown as Point };
}
const overlaps = (box: Box, polygon: Polygon) => [0, 1, 2].every((axis) =>
  polygon.points.some((point) => point[axis]! >= box.min[axis]!) && polygon.points.some((point) => point[axis]! <= box.max[axis]!));

const COPLANAR = 0, FRONT = 1, BACK = 2, SPANNING = 3;

/** Sorts `polygon` by `plane`: into the coplanar lists by which way it faces, or front and back, split if it spans. */
function split(plane: Plane, polygon: Polygon, coplanarFront: Polygon[], coplanarBack: Polygon[], front: Polygon[], back: Polygon[], epsilon: number): void {
  let kind = 0;
  const types = polygon.points.map((point) => {
    const distance = dot(plane.normal, point) - plane.w;
    const type = distance < -epsilon ? BACK : distance > epsilon ? FRONT : COPLANAR;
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

/**
 * A node of the tree: the plane it splits by, the polygons in that plane, and what lies in front and behind. Every
 * walk through a tree goes by a list of nodes still to visit rather than by recursion, since a convex solid's tree
 * is as deep as it has faces.
 */
class Partition {
  plane: Plane | undefined;
  front: Partition | undefined;
  back: Partition | undefined;
  polygons: Polygon[] = [];
  /** At the root: the box round the solid the tree was made from, and whether the tree is turned inside out. */
  box: Box | undefined;
  inverted = false;

  constructor(readonly epsilon: number, readonly work: Work, polygons?: readonly Polygon[]) {
    if (polygons) { this.box = boxOf(polygons, epsilon); this.build(polygons); }
  }

  #spend(): void { if (--this.work.left < 0) throw new BooleanTooComplex("The boolean took too much work."); }

  /** Every node: this one, then what lies in front, then what lies behind. */
  #nodes(): Partition[] {
    const out: Partition[] = [], stack: Partition[] = [this];
    while (stack.length) {
      const node = stack.pop()!;
      out.push(node);
      if (node.back) stack.push(node.back);
      if (node.front) stack.push(node.front);
    }
    return out;
  }

  invert(): void {
    for (const node of this.#nodes()) {
      node.polygons = node.polygons.map(flipped);
      if (node.plane) node.plane = flippedPlane(node.plane);
      [node.front, node.back] = [node.back, node.front];
    }
    this.inverted = !this.inverted;
  }

  /** What of `polygons` lies outside the solid this tree bounds (inside it once the tree is turned inside out). */
  clip(polygons: readonly Polygon[]): Polygon[] {
    // Beyond the box round the solid nothing can be in it: such polygons are outside it, or (turned) inside.
    const near: Polygon[] = [], out: Polygon[] = [];
    for (const polygon of polygons) {
      if (!this.box || overlaps(this.box, polygon)) near.push(polygon);
      else if (!this.inverted) out.push(polygon);
    }
    const work: [Partition, Polygon[]][] = [[this, near]];
    while (work.length) {
      const [node, list] = work.pop()!;
      if (!node.plane) { out.push(...list); continue; }
      const front: Polygon[] = [], back: Polygon[] = [];
      for (const polygon of list) { this.#spend(); split(node.plane, polygon, front, back, front, back, this.epsilon); }
      // Behind a node with nothing behind it is inside the solid.
      if (node.back) work.push([node.back, back]);
      if (node.front) work.push([node.front, front]); else out.push(...front);
    }
    return out;
  }

  /** This tree's polygons with what of them lies inside `other` taken away. */
  clipTo(other: Partition): void {
    for (const node of this.#nodes()) node.polygons = other.clip(node.polygons);
  }

  all(): Polygon[] {
    return this.#nodes().flatMap((node) => node.polygons);
  }

  build(polygons: readonly Polygon[]): void {
    const work: [Partition, readonly Polygon[]][] = [[this, polygons]];
    while (work.length) {
      const [node, list] = work.pop()!;
      if (list.length === 0) continue;
      node.plane ??= list[0]!.plane;
      const front: Polygon[] = [], back: Polygon[] = [];
      for (const polygon of list) {
        // What gave the node its plane stays at it whatever the tolerance makes of it, so every step places one.
        if (polygon.plane === node.plane) { node.polygons.push(polygon); continue; }
        this.#spend();
        split(node.plane, polygon, node.polygons, node.polygons, front, back, this.epsilon);
      }
      if (back.length) work.push([node.back ??= new Partition(this.epsilon, this.work), back]);
      if (front.length) work.push([node.front ??= new Partition(this.epsilon, this.work), front]);
    }
  }
}

/**
 * A mesh's faces as polygons, each corner carried through `transform` (a column-major 4x4 matrix). A mirroring
 * transform turns each face's corners round, so it still faces out; a face bending out of its own plane by more than
 * `epsilon` goes in as its triangles, which a tree can always place.
 */
export function meshPolygons(mesh: PolyMesh, transform: ArrayLike<number>, epsilon = EPSILON): Polygon[] {
  const e = transform;
  const point = (vertex: number): Point => {
    const x = mesh.positions[vertex * 3]!, y = mesh.positions[vertex * 3 + 1]!, z = mesh.positions[vertex * 3 + 2]!;
    return [e[0]! * x + e[4]! * y + e[8]! * z + e[12]!, e[1]! * x + e[5]! * y + e[9]! * z + e[13]!, e[2]! * x + e[6]! * y + e[10]! * z + e[14]!];
  };
  const mirrored = e[0]! * (e[5]! * e[10]! - e[6]! * e[9]!) - e[4]! * (e[1]! * e[10]! - e[2]! * e[9]!) + e[8]! * (e[1]! * e[6]! - e[2]! * e[5]!) < 0;
  const ordered = (points: Point[]) => (mirrored ? points.reverse() : points);
  let triangles: Uint32Array | undefined;
  let next = 0;
  const out: Polygon[] = [];
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    // Face f's triangles follow those of the faces before it, its corner count less two of them.
    const first = next;
    next += Math.max(0, end - start - 2);
    const points = ordered(Array.from({ length: end - start }, (_, corner) => point(mesh.faceVertices[start + corner]!)));
    const plane = planeOf(points);
    if (!plane) continue;
    const own = { smoothing: mesh.smoothing[face] ?? 0, material: materialId(mesh, face), source: face };
    if (points.every((corner) => Math.abs(dot(plane.normal, corner) - plane.w) <= epsilon)) { out.push({ points, plane, ...own }); continue; }
    triangles ??= triangulateCorners(mesh);
    for (let at = first; at < next; at += 1) {
      const corners = [triangles[at * 3]!, triangles[at * 3 + 1]!, triangles[at * 3 + 2]!];
      // Ear clipping pads a face with empty triangles where it needs fewer.
      if (corners[0] === corners[1] || corners[1] === corners[2]) continue;
      const piece = ordered(corners.map((corner) => point(mesh.faceVertices[corner]!)));
      const flat = planeOf(piece);
      if (flat) out.push({ points: piece, plane: flat, ...own });
    }
  }
  return out;
}

/** The boolean of two meshes' polygons (each already in the result's space). */
export function booleanPolygons(a: readonly Polygon[], b: readonly Polygon[], operation: BooleanOperation, epsilon = EPSILON, work: Work = { left: BOOLEAN_WORK }): Polygon[] {
  // B's faces are told from A's by a negative source.
  const tagged = b.map((polygon) => ({ ...polygon, source: -1 - polygon.source }));
  // An empty operand clips nothing away and keeps nothing in.
  if (a.length === 0 || tagged.length === 0) {
    if (operation === "union") return a.length ? [...a] : tagged;
    if (operation === "subtraction_ab") return tagged.length ? [] : [...a];
    if (operation === "subtraction_ba") return a.length ? [] : tagged;
    return [];
  }
  const [first, second] = operation === "subtraction_ba" ? [tagged, a] : [a, tagged];
  const p = new Partition(epsilon, work, first), q = new Partition(epsilon, work, second);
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

/**
 * How far off a plane a point may lie and still be in it: a hundred-thousandth, or a millionth of how far the
 * placed operands reach from the origin where that is more, as their positions keep about seven digits.
 */
function toleranceFor(placed: readonly { readonly mesh: PolyMesh; readonly matrix: ArrayLike<number> }[]): number {
  let reach = 0;
  for (const { mesh, matrix: e } of placed) {
    if (mesh.positions.length === 0) continue;
    const { min, max } = meshBounds(mesh);
    for (const x of [min[0], max[0]]) for (const y of [min[1], max[1]]) for (const z of [min[2], max[2]]) {
      reach = Math.max(reach, Math.abs(e[0]! * x + e[4]! * y + e[8]! * z + e[12]!), Math.abs(e[1]! * x + e[5]! * y + e[9]! * z + e[13]!),
        Math.abs(e[2]! * x + e[6]! * y + e[10]! * z + e[14]!));
    }
  }
  return Math.max(EPSILON, reach * 1e-6);
}

/** The boolean of two meshes, each placed by its matrix in the result's space; no mesh, and a note, when there can be none. */
export function booleanMesh(placed: readonly [{ readonly mesh: PolyMesh; readonly matrix: ArrayLike<number> }, { readonly mesh: PolyMesh; readonly matrix: ArrayLike<number> }],
  operation: BooleanOperation): { mesh?: PolyMesh; note?: string } {
  if (Math.max(...placed.map(({ mesh }) => faceCount(mesh))) > MAX_BOOLEAN_FACES) {
    return { note: `An operand has more than ${MAX_BOOLEAN_FACES.toLocaleString("en-US")} faces, too many for a boolean.` };
  }
  const epsilon = toleranceFor(placed);
  try {
    const [a, b] = placed.map(({ mesh, matrix }) => meshPolygons(mesh, matrix, epsilon)) as [Polygon[], Polygon[]];
    return { mesh: polygonsMesh(booleanPolygons(a, b, operation, epsilon), epsilon) };
  } catch (error) {
    if (error instanceof BooleanTooComplex) return { note: "This boolean takes too long to work out; give its operands fewer faces." };
    throw error;
  }
}

/** Whether corner `c` lies on the segment from `a` to `b`, strictly between them. */
function between(a: Point, b: Point, c: Point, epsilon: number): boolean {
  const ab: Point = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], ac: Point = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
  const length = dot(ab, ab);
  const t = dot(ab, ac) / length;
  if (t <= 1e-9 || t >= 1 - 1e-9) return false;
  const off: Point = [ac[0] - ab[0] * t, ac[1] - ab[1] * t, ac[2] - ab[2] * t];
  return dot(off, off) < epsilon * epsilon * 4;
}

/**
 * The pieces of one face (welded corner loops, all wound the same way) joined into as few faces as their outline
 * allows: corners of one piece lying along another's edge are put into that edge, edges two pieces share drop
 * out, and what is left is traced into loops. Pieces that would join into a face with a hole, or touch at a
 * corner only, stay as they are.
 */
function joinPieces(loops: number[][], points: readonly Point[], normal: Point, epsilon: number): number[][] {
  if (loops.length < 2 || loops.length > MAX_JOINED_PIECES) return loops;
  const used = [...new Set(loops.flat())];
  const filled = loops.map((loop) => loop.flatMap((corner, index) => {
    const next = loop[(index + 1) % loop.length]!;
    const on = used.filter((other) => other !== corner && other !== next && between(points[corner]!, points[next]!, points[other]!, epsilon));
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

/**
 * Corners lying along another face's edge put into that edge, so neighbouring faces share their edges again where
 * only one of them was cut (the other lay beyond the box round the other solid). Only an edge with no twin running
 * the other way can lack a corner, and only the ends of such edges can be the corners it lacks.
 */
function closeTJunctions(starts: readonly number[], vertices: readonly number[], points: readonly Point[], epsilon: number): { starts: number[]; vertices: number[] } {
  const visit = (each: (corner: number, a: number, b: number) => void) => {
    for (let face = 0; face + 1 < starts.length; face += 1) {
      const from = starts[face]!, to = starts[face + 1]!;
      for (let corner = from; corner < to; corner += 1) each(corner, vertices[corner]!, vertices[corner + 1 < to ? corner + 1 : from]!);
    }
  };
  const directed = new Set<number>();
  visit((_, a, b) => directed.add(a * points.length + b));
  const lonely: [number, number, number][] = [];
  const ends = new Set<number>();
  visit((corner, a, b) => { if (!directed.has(b * points.length + a)) { lonely.push([corner, a, b]); ends.add(a).add(b); } });
  const candidates = [...ends];
  const inserted = new Map<number, number[]>();
  for (const [corner, a, b] of lonely) {
    const p = points[a]!, q = points[b]!;
    const near = (r: Point) => [0, 1, 2].every((axis) => r[axis]! >= Math.min(p[axis]!, q[axis]!) - epsilon && r[axis]! <= Math.max(p[axis]!, q[axis]!) + epsilon);
    const on = candidates.filter((c) => c !== a && c !== b && near(points[c]!) && between(p, q, points[c]!, epsilon));
    const distance = (vertex: number) => { const r = points[vertex]!; return (r[0] - p[0]) ** 2 + (r[1] - p[1]) ** 2 + (r[2] - p[2]) ** 2; };
    if (on.length) inserted.set(corner, on.sort((x, y) => distance(x) - distance(y)));
  }
  if (inserted.size === 0) return { starts: [...starts], vertices: [...vertices] };
  const nextStarts = [0], nextVertices: number[] = [];
  for (let face = 0; face + 1 < starts.length; face += 1) {
    for (let corner = starts[face]!; corner < starts[face + 1]!; corner += 1) nextVertices.push(vertices[corner]!, ...(inserted.get(corner) ?? []));
    nextStarts.push(nextVertices.length);
  }
  return { starts: nextStarts, vertices: nextVertices };
}

/** Polygons as a mesh, corners within `epsilon` (a hundred-thousandth unless given) of each other welded into one vertex. */
export function polygonsMesh(polygons: readonly Polygon[], epsilon = EPSILON): PolyMesh {
  const index = new Map<string, number>();
  const positions: number[] = [];
  const points: Point[] = [];
  const starts = [0], vertices: number[] = [], smoothing: number[] = [], ids: number[] = [];
  const key = (point: Point) => `${Math.round(point[0] / epsilon)},${Math.round(point[1] / epsilon)},${Math.round(point[2] / epsilon)}`;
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
    for (const loop of joinPieces(loops, points, normal, epsilon)) {
      vertices.push(...loop);
      starts.push(vertices.length);
      smoothing.push(group);
      ids.push(material);
    }
  }
  const closed = closeTJunctions(starts, vertices, points, epsilon);
  return {
    positions: Float32Array.from(positions), faceStarts: Uint32Array.from(closed.starts), faceVertices: Uint32Array.from(closed.vertices), smoothing: Uint32Array.from(smoothing),
    ...(ids.some((id) => id !== 1) ? { materialIds: Uint32Array.from(ids) } : {}),
  };
}
