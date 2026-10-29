/**
 * Unfold: islands laid flat by least squares conformal maps, the mapping that keeps every triangle's angles as
 * nearly as can be, two of an island's vertices pinned. A closed surface opens where Break cut its seams; an island
 * with no open edge at all cannot be laid flat and is left as it is. Each unfolded island keeps the area it had
 * (so its texels stay as dense), turns to its smallest box and stays where it was.
 */
import { faceCount, triangulateCorners, type PolyMesh } from "../mesh/polymesh";
import { isOpen, uvTopology, vertexPoint, type UvTopology } from "./topology";
import { smallestBox } from "./unwrap";

/** Rows of the least-squares system: each a few unknowns with their factors, and what the pinned vertices add. */
interface Rows { starts: number[]; columns: number[]; factors: number[]; constants: number[] }

const dot = (a: Float64Array, b: Float64Array) => { let total = 0; for (let index = 0; index < a.length; index += 1) total += a[index]! * b[index]!; return total; };

/** The x making |A x + c| least: conjugate gradients on the normal equations, scaled by their diagonal. */
function leastSquares(rows: Rows, size: number): Float64Array {
  const x = new Float64Array(size), b = new Float64Array(size), diagonal = new Float64Array(size);
  const count = rows.constants.length;
  for (let row = 0; row < count; row += 1) {
    for (let at = rows.starts[row]!; at < rows.starts[row + 1]!; at += 1) {
      b[rows.columns[at]!]! -= rows.factors[at]! * rows.constants[row]!;
      diagonal[rows.columns[at]!]! += rows.factors[at]! ** 2;
    }
  }
  /** `out` = AᵀA `p`. */
  const normal = (p: Float64Array, out: Float64Array) => {
    out.fill(0);
    for (let row = 0; row < count; row += 1) {
      const from = rows.starts[row]!, to = rows.starts[row + 1]!;
      let sum = 0;
      for (let at = from; at < to; at += 1) sum += rows.factors[at]! * p[rows.columns[at]!]!;
      for (let at = from; at < to; at += 1) out[rows.columns[at]!]! += rows.factors[at]! * sum;
    }
  };
  const r = b.slice(), z = r.map((value, index) => value / (diagonal[index] || 1)), p = z.slice(), q = new Float64Array(size);
  let rz = dot(r, z);
  const enough = 1e-20 * Math.max(dot(b, b), 1e-300), limit = Math.min(20000, Math.max(500, 2 * size));
  for (let step = 0; step < limit && dot(r, r) > enough; step += 1) {
    normal(p, q);
    const alpha = rz / dot(p, q);
    if (!Number.isFinite(alpha)) break;
    for (let index = 0; index < size; index += 1) { x[index]! += alpha * p[index]!; r[index]! -= alpha * q[index]!; z[index] = r[index]! / (diagonal[index] || 1); }
    const next = dot(r, z), beta = next / rz;
    rz = next;
    for (let index = 0; index < size; index += 1) p[index] = z[index]! + beta * p[index]!;
  }
  return x;
}

const position = (mesh: PolyMesh, topology: UvTopology, vertex: number): [number, number, number] => {
  const at = topology.modelVertex[vertex]! * 3;
  return [mesh.positions[at]!, mesh.positions[at + 1]!, mesh.positions[at + 2]!];
};
const distance = (a: readonly number[], b: readonly number[]) => Math.hypot(a[0]! - b[0]!, a[1]! - b[1]!, a[2]! - b[2]!);

/** One island laid flat: its UV vertices' new (u, v), before it is scaled, turned and placed; undefined when it cannot be. */
function flatten(mesh: PolyMesh, topology: UvTopology, triangles: readonly (readonly [number, number, number])[], vertices: readonly number[]): Float64Array | undefined {
  const local = new Map(vertices.map((vertex, index) => [vertex, index]));
  // Pins: a vertex farthest from the first, and the one farthest from that.
  const far = (from: number) => vertices.reduce((best, vertex) => (distance(position(mesh, topology, vertex), position(mesh, topology, from)) > distance(position(mesh, topology, best), position(mesh, topology, from)) ? vertex : best), from);
  const first = far(vertices[0]!), second = far(first);
  const span = distance(position(mesh, topology, first), position(mesh, topology, second));
  if (first === second || span < 1e-12) return undefined;
  const pinned = new Map([[first, [0, 0]], [second, [span, 0]]]);
  const free = new Map<number, number>();
  for (const vertex of vertices) if (!pinned.has(vertex)) free.set(vertex, free.size);
  const rows: Rows = { starts: [0], columns: [], factors: [], constants: [] };
  for (const [a, b, c] of triangles) {
    const p = [a, b, c].map((vertex) => position(mesh, topology, vertex));
    const e = [0, 1, 2].map((axis) => p[1]![axis]! - p[0]![axis]!), f = [0, 1, 2].map((axis) => p[2]![axis]! - p[0]![axis]!);
    const n = [e[1]! * f[2]! - e[2]! * f[1]!, e[2]! * f[0]! - e[0]! * f[2]!, e[0]! * f[1]! - e[1]! * f[0]!];
    const twice = Math.hypot(n[0]!, n[1]!, n[2]!), length = Math.hypot(e[0]!, e[1]!, e[2]!);
    if (twice < 1e-12 * Math.max(1, length * length) || length < 1e-12) continue;
    // The triangle in its own plane: its first edge along x, its normal out of the page.
    const x1 = length, x2 = (f[0]! * e[0]! + f[1]! * e[1]! + f[2]! * e[2]!) / length, y2 = twice / length;
    const xs = [0, x1, x2], ys = [0, 0, y2];
    const scale = 1 / Math.sqrt(twice);
    // W_j = (x_{j+2} - x_{j+1}) + i (y_{j+2} - y_{j+1}): Σ W_j U_j is zero for every turn and scale of the triangle.
    const w = [0, 1, 2].map((j) => [(xs[(j + 2) % 3]! - xs[(j + 1) % 3]!) * scale, (ys[(j + 2) % 3]! - ys[(j + 1) % 3]!) * scale] as const);
    const corners = [a, b, c];
    for (const part of [0, 1] as const) {
      let constant = 0;
      corners.forEach((vertex, j) => {
        const [re, im] = w[j]!;
        // Real part: re u - im v; imaginary part: im u + re v.
        const [fu, fv] = part === 0 ? [re, -im] : [im, re];
        const pin = pinned.get(vertex);
        if (pin) { constant += fu * pin[0]! + fv * pin[1]!; return; }
        const index = free.get(vertex)!;
        rows.columns.push(index * 2, index * 2 + 1);
        rows.factors.push(fu, fv);
      });
      rows.constants.push(constant);
      rows.starts.push(rows.columns.length);
    }
  }
  if (rows.constants.length === 0) return undefined;
  const solved = leastSquares(rows, free.size * 2);
  const out = new Float64Array(vertices.length * 2);
  for (const vertex of vertices) {
    const at = local.get(vertex)! * 2, pin = pinned.get(vertex), index = free.get(vertex);
    out[at] = pin ? pin[0]! : solved[index! * 2]!;
    out[at + 1] = pin ? pin[1]! : solved[index! * 2 + 1]!;
  }
  return out.every(Number.isFinite) ? out : undefined;
}

/** Twice the area of triangles in (u, v), counted with their turn: positive where they keep the model's winding. */
function signedArea(triangles: readonly (readonly [number, number, number])[], at: (vertex: number) => readonly [number, number]): number {
  let total = 0;
  for (const [a, b, c] of triangles) {
    const [au, av] = at(a), [bu, bv] = at(b), [cu, cv] = at(c);
    total += (bu - au) * (cv - av) - (bv - av) * (cu - au);
  }
  return total;
}

/**
 * The islands holding `faces` (every island when none are given) unfolded; `closed` counts those left alone as they
 * have no open edge to open from, and `folded` the triangles that came out turned over. `uvs` is undefined when
 * nothing was unfolded.
 */
export function unfoldIslands(mesh: PolyMesh, uvs: Float32Array, faces?: ReadonlySet<number>): { uvs?: Float32Array; closed: number; folded: number } {
  const topology = uvTopology(mesh, uvs);
  const chosen = new Set(faces ? [...faces].map((face) => topology.islandOf[face]!) : Array.from({ length: topology.islands }, (_, island) => island));
  const corners = triangulateCorners(mesh);
  const byIsland = new Map<number, [number, number, number][]>();
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const island = topology.islandOf[face]!;
    if (!chosen.has(island)) continue;
    let list = byIsland.get(island);
    if (!list) { list = []; byIsland.set(island, list); }
    for (let at = (mesh.faceStarts[face]! - 2 * face) * 3; at < (mesh.faceStarts[face + 1]! - 2 * (face + 1)) * 3; at += 3) {
      const [a, b, c] = [corners[at]!, corners[at + 1]!, corners[at + 2]!].map((corner) => topology.vertexOf[corner]!) as [number, number, number];
      if (a !== b && b !== c && a !== c) list.push([a, b, c]);
    }
  }
  const open = new Set<number>();
  for (const edge of topology.edges) if (isOpen(edge)) open.add(topology.islandOf[topology.faceOf[edge.sides[0]!]!]!);
  const out = uvs.slice();
  let changed = false, closed = 0, folded = 0;
  for (const [island, triangles] of byIsland) {
    if (!open.has(island)) { closed += 1; continue; }
    const vertices = [...new Set(triangles.flat())];
    const flat = flatten(mesh, topology, triangles, vertices);
    if (!flat) continue;
    const index = new Map(vertices.map((vertex, at) => [vertex, at]));
    const now = (vertex: number): [number, number] => [flat[index.get(vertex)! * 2]!, flat[index.get(vertex)! * 2 + 1]!];
    const before = (vertex: number) => vertexPoint(topology, uvs, vertex);
    // Mirrored, as a solution may come out, it is turned round; then scaled to the area the island had.
    const mirror = signedArea(triangles, now) < 0 ? -1 : 1;
    const was = Math.abs(signedArea(triangles, before)), made = Math.abs(signedArea(triangles, now));
    let points = vertices.flatMap((vertex) => { const [u, v] = now(vertex); return [mirror * u, v]; });
    const box = (values: readonly number[], offset: number) => {
      let low = Infinity, high = -Infinity;
      for (let at = offset; at < values.length; at += 2) { low = Math.min(low, values[at]!); high = Math.max(high, values[at]!); }
      return [low, high] as const;
    };
    const [u0, u1] = box(points, 0), [v0, v1] = box(points, 1);
    const grow = was > 1e-12 && made > 1e-30 ? Math.sqrt(was / made) : 1 / Math.max(1e-12, u1 - u0, v1 - v0);
    points = smallestBox(points.map((value) => value * grow));
    // Placed with the middle of its box where the middle of the island's box was.
    const old = vertices.flatMap((vertex) => before(vertex));
    const [ou0, ou1] = box(old, 0), [ov0, ov1] = box(old, 1), [nu0, nu1] = box(points, 0), [nv0, nv1] = box(points, 1);
    const shiftU = (ou0 + ou1) / 2 - (nu0 + nu1) / 2, shiftV = (ov0 + ov1) / 2 - (nv0 + nv1) / 2;
    vertices.forEach((vertex, at) => {
      for (const corner of topology.corners[vertex]!) { out[corner * 2] = points[at * 2]! + shiftU; out[corner * 2 + 1] = points[at * 2 + 1]! + shiftV; }
    });
    // Faces turned over: where too few seams let the surface open, it folds over itself there.
    for (const [a, b, c] of triangles) if (signedArea([[a, b, c]], (vertex) => [points[index.get(vertex)! * 2]!, points[index.get(vertex)! * 2 + 1]!]) < 0) folded += 1;
    changed = true;
  }
  return { ...(changed ? { uvs: out } : {}), closed, folded };
}
