/**
 * Unfold: islands laid flat by least squares conformal maps, the mapping that keeps every triangle's angles as
 * nearly as can be, two of an island's vertices pinned. A closed surface opens where Break cut its seams; an island
 * with no open edge at all cannot be laid flat and is left as it is. Each unfolded island keeps the area it had
 * (so its texels stay as dense), turns to its smallest box and stays where it was. Pinned vertices stay where they
 * are: two or more on an island hold it in place (and set its size), one keeps that vertex where it was. A face with
 * corners along a straight edge (as Booleans leave them) is split into triangles from a corner off that edge, so
 * every corner holds the face's shape; a corner left in triangles with no area goes where it stands along its edge.
 * The solve has a budget of work: an island it cannot settle within that is left as it was, for Break to cut into
 * smaller ones.
 */
import { faceCount, triangulateCorners, type PolyMesh } from "../mesh/polymesh";
import { isOpen, uvTopology, vertexPoint, type UvTopology } from "./topology";
import { smallestBox } from "./unwrap";

/** Rows of the least-squares system: each a few unknowns with their factors, and what the pinned vertices add. */
interface Rows { starts: number[]; columns: number[]; factors: number[]; constants: number[] }
type Triangle = readonly [number, number, number];

/** The multiply-adds one Unfold may spend solving, shared by its islands: a few seconds' work. */
export const UNFOLD_WORK = 6e9;

const dot = (a: Float64Array, b: Float64Array) => { let total = 0; for (let index = 0; index < a.length; index += 1) total += a[index]! * b[index]!; return total; };

/**
 * The x making |A x + c| least: conjugate gradients on the normal equations, scaled by their diagonal; undefined
 * when `budget` runs out before it settles.
 */
function leastSquares(rows: Rows, size: number, budget: { work: number }): Float64Array | undefined {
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
  const enough = 1e-20 * Math.max(dot(b, b), 1e-300), limit = Math.min(20000, Math.max(500, 2 * size)), cost = 2 * rows.factors.length + 6 * size;
  for (let step = 0; step < limit && dot(r, r) > enough; step += 1) {
    if ((budget.work -= cost) < 0) return undefined;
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

/** A triangle on the model, in its own plane: its first edge along x, its third corner at (x2, y2), y2 above 0; undefined with no area. */
function inPlane(mesh: PolyMesh, topology: UvTopology, [a, b, c]: Triangle): { x1: number; x2: number; y2: number; twice: number } | undefined {
  const p = [a, b, c].map((vertex) => position(mesh, topology, vertex));
  const e = [0, 1, 2].map((axis) => p[1]![axis]! - p[0]![axis]!), f = [0, 1, 2].map((axis) => p[2]![axis]! - p[0]![axis]!);
  const twice = Math.hypot(e[1]! * f[2]! - e[2]! * f[1]!, e[2]! * f[0]! - e[0]! * f[2]!, e[0]! * f[1]! - e[1]! * f[0]!), length = Math.hypot(e[0]!, e[1]!, e[2]!);
  if (twice < 1e-12 * Math.max(1, length * length) || length < 1e-12) return undefined;
  return { x1: length, x2: (f[0]! * e[0]! + f[1]! * e[1]! + f[2]! * e[2]!) / length, y2: twice / length, twice };
}

/**
 * A face's triangles, by corner: as the mesh splits it, unless that leaves triangles with no area (a fan from a corner
 * on a straight run of corners), then a fan from the first corner giving none, all turning the face's way.
 */
function faceTriangles(mesh: PolyMesh, corners: Uint32Array, face: number): Triangle[] {
  const start = mesh.faceStarts[face]!, count = mesh.faceStarts[face + 1]! - start;
  const own: Triangle[] = [];
  for (let at = (start - 2 * face) * 3; at < (start + count - 2 * (face + 1)) * 3; at += 3) own.push([corners[at]!, corners[at + 1]!, corners[at + 2]!]);
  const point = (corner: number) => { const at = mesh.faceVertices[corner]! * 3; return [mesh.positions[at]!, mesh.positions[at + 1]!, mesh.positions[at + 2]!] as const; };
  // The face's normal (Newell's), and twice a triangle's area along it.
  const normal = [0, 0, 0];
  for (let k = 0; k < count; k += 1) {
    const [x0, y0, z0] = point(start + k), [x1, y1, z1] = point(start + ((k + 1) % count));
    normal[0] += (y0 - y1) * (z0 + z1); normal[1] += (z0 - z1) * (x0 + x1); normal[2] += (x0 - x1) * (y0 + y1);
  }
  const size = Math.hypot(normal[0]!, normal[1]!, normal[2]!);
  const turn = ([a, b, c]: Triangle) => {
    const pa = point(a), pb = point(b), pc = point(c);
    const e = [pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]], f = [pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]];
    const n = [e[1]! * f[2]! - e[2]! * f[1]!, e[2]! * f[0]! - e[0]! * f[2]!, e[0]! * f[1]! - e[1]! * f[0]!];
    return (n[0]! * normal[0]! + n[1]! * normal[1]! + n[2]! * normal[2]!) / (size || 1) / Math.max(1, Math.hypot(e[0]!, e[1]!, e[2]!) ** 2);
  };
  if (count < 4 || size === 0 || own.every((triangle) => turn(triangle) > 1e-12)) return own;
  for (let first = 0; first < count; first += 1) {
    const fan = Array.from({ length: count - 2 }, (_, k): Triangle => [start + first, start + ((first + k + 1) % count), start + ((first + k + 2) % count)]);
    if (fan.every((triangle) => turn(triangle) > 1e-12)) return fan;
  }
  return own;
}

/**
 * One island laid flat: its UV vertices' new (u, v), held by `pins` where two or more are given, else by two vertices
 * far apart, before the island is scaled, turned and placed; undefined when it cannot be, "large" when the budget ran out.
 */
function flatten(mesh: PolyMesh, topology: UvTopology, solid: readonly Triangle[], thin: readonly Triangle[], vertices: readonly number[],
  pins: ReadonlyMap<number, readonly [number, number]> | undefined, budget: { work: number }): Float64Array | "large" | undefined {
  const local = new Map(vertices.map((vertex, index) => [vertex, index]));
  let pinned: ReadonlyMap<number, readonly [number, number]>;
  if (pins && pins.size >= 2) pinned = pins;
  else {
    // A vertex farthest from the first, and the one farthest from that, among those with equations of their own.
    const candidates = [...new Set(solid.flat())];
    const far = (from: number) => candidates.reduce((best, vertex) => (distance(position(mesh, topology, vertex), position(mesh, topology, from)) > distance(position(mesh, topology, best), position(mesh, topology, from)) ? vertex : best), from);
    const first = far(candidates[0]!), second = far(first);
    const span = distance(position(mesh, topology, first), position(mesh, topology, second));
    if (first === second || span < 1e-12) return undefined;
    pinned = new Map([[first, [0, 0]], [second, [span, 0]]]);
  }
  const free = new Map<number, number>();
  for (const vertex of vertices) if (!pinned.has(vertex)) free.set(vertex, free.size);
  const rows: Rows = { starts: [0], columns: [], factors: [], constants: [] };
  for (const triangle of solid) {
    const plane = inPlane(mesh, topology, triangle);
    if (!plane) continue;
    const xs = [0, plane.x1, plane.x2], ys = [0, 0, plane.y2];
    const scale = 1 / Math.sqrt(plane.twice);
    // W_j = (x_{j+2} - x_{j+1}) + i (y_{j+2} - y_{j+1}): Σ W_j U_j is zero for every turn and scale of the triangle.
    const w = [0, 1, 2].map((j) => [(xs[(j + 2) % 3]! - xs[(j + 1) % 3]!) * scale, (ys[(j + 2) % 3]! - ys[(j + 1) % 3]!) * scale] as const);
    for (const part of [0, 1] as const) {
      let constant = 0;
      triangle.forEach((vertex, j) => {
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
  const solved = leastSquares(rows, free.size * 2, budget);
  if (!solved) return "large";
  const out = new Float64Array(vertices.length * 2);
  for (const vertex of vertices) {
    const at = local.get(vertex)! * 2, pin = pinned.get(vertex), index = free.get(vertex);
    out[at] = pin ? pin[0]! : solved[index! * 2]!;
    out[at + 1] = pin ? pin[1]! : solved[index! * 2 + 1]!;
  }
  // Corners in triangles with no area alone have no equation: each goes where it stands between the other two corners
  // of such a triangle (on one line with it), once those are placed.
  const placed = new Set([...pinned.keys(), ...solid.flat()]);
  for (let progress = true; progress;) {
    progress = false;
    for (const triangle of thin) {
      for (let k = 0; k < 3; k += 1) {
        const vertex = triangle[k]!, a = triangle[(k + 1) % 3]!, b = triangle[(k + 2) % 3]!;
        if (placed.has(vertex) || !placed.has(a) || !placed.has(b)) continue;
        const pa = position(mesh, topology, a), pb = position(mesh, topology, b), pv = position(mesh, topology, vertex);
        const span = (pb[0]! - pa[0]!) ** 2 + (pb[1]! - pa[1]!) ** 2 + (pb[2]! - pa[2]!) ** 2;
        const t = span > 0 ? ((pv[0]! - pa[0]!) * (pb[0]! - pa[0]!) + (pv[1]! - pa[1]!) * (pb[1]! - pa[1]!) + (pv[2]! - pa[2]!) * (pb[2]! - pa[2]!)) / span : 0;
        const [ia, ib, iv] = [a, b, vertex].map((item) => local.get(item)! * 2) as [number, number, number];
        out[iv] = out[ia]! + t * (out[ib]! - out[ia]!);
        out[iv + 1] = out[ia + 1]! + t * (out[ib + 1]! - out[ia + 1]!);
        placed.add(vertex);
        progress = true;
      }
    }
  }
  return out.every(Number.isFinite) ? out : undefined;
}

/** Twice the area of triangles in (u, v), counted with their turn: positive where they keep the model's winding. */
function signedArea(triangles: readonly Triangle[], at: (vertex: number) => readonly [number, number]): number {
  let total = 0;
  for (const [a, b, c] of triangles) {
    const [au, av] = at(a), [bu, bv] = at(b), [cu, cv] = at(c);
    total += (bu - au) * (cv - av) - (bv - av) * (cu - au);
  }
  return total;
}

/** Twice their area in (u, v), each triangle counted whichever way it turns: parts folded over one another do not cancel. */
const fullArea = (triangles: readonly Triangle[], at: (vertex: number) => readonly [number, number]) =>
  triangles.reduce((total, triangle) => total + Math.abs(signedArea([triangle], at)), 0);

/**
 * The islands holding `faces` (every island when none are given) unfolded, the UV vertices of the `pins` corners
 * staying where they are; `closed` counts the islands left alone as they have no open edge to open from, `large`
 * those left as they were because the work ran out, and `folded` the triangles that came out turned over. `uvs` is
 * undefined when nothing was unfolded. `work` is the budget for the solve (see UNFOLD_WORK).
 */
export function unfoldIslands(mesh: PolyMesh, uvs: Float32Array, faces?: ReadonlySet<number>, pins?: ReadonlySet<number>, work = UNFOLD_WORK): { uvs?: Float32Array; closed: number; folded: number; large: number } {
  const topology = uvTopology(mesh, uvs);
  const chosen = new Set(faces ? [...faces].map((face) => topology.islandOf[face]!) : Array.from({ length: topology.islands }, (_, island) => island));
  const corners = triangulateCorners(mesh);
  // Each island's triangles, those with area on the model apart from those without.
  const byIsland = new Map<number, { solid: Triangle[]; thin: Triangle[] }>();
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const island = topology.islandOf[face]!;
    if (!chosen.has(island)) continue;
    let lists = byIsland.get(island);
    if (!lists) { lists = { solid: [], thin: [] }; byIsland.set(island, lists); }
    for (const own of faceTriangles(mesh, corners, face)) {
      const triangle = own.map((corner) => topology.vertexOf[corner]!) as [number, number, number];
      const [a, b, c] = triangle;
      if (a !== b && b !== c && a !== c) (inPlane(mesh, topology, triangle) ? lists.solid : lists.thin).push(triangle);
    }
  }
  const open = new Set<number>();
  for (const edge of topology.edges) if (isOpen(edge)) open.add(topology.islandOf[topology.faceOf[edge.sides[0]!]!]!);
  const out = uvs.slice();
  const before = (vertex: number) => vertexPoint(topology, uvs, vertex);
  const box = (values: readonly number[], offset: number) => {
    let low = Infinity, high = -Infinity;
    for (let at = offset; at < values.length; at += 2) { low = Math.min(low, values[at]!); high = Math.max(high, values[at]!); }
    return [low, high] as const;
  };
  const budget = { work };
  let changed = false, closed = 0, folded = 0, large = 0;
  for (const [island, { solid, thin }] of byIsland) {
    if (!open.has(island)) { closed += 1; continue; }
    if (solid.length === 0) continue;
    const vertices = [...new Set([...solid.flat(), ...thin.flat()])];
    const held = pins ? vertices.filter((vertex) => topology.corners[vertex]!.some((corner) => pins.has(corner))) : [];
    const flat = flatten(mesh, topology, solid, thin, vertices, held.length >= 2 ? new Map(held.map((vertex) => [vertex, before(vertex)])) : undefined, budget);
    if (flat === "large") { large += 1; continue; }
    if (!flat) continue;
    const index = new Map(vertices.map((vertex, at) => [vertex, at]));
    const now = (vertex: number): [number, number] => [flat[index.get(vertex)! * 2]!, flat[index.get(vertex)! * 2 + 1]!];
    let points: number[], shiftU = 0, shiftV = 0;
    if (held.length >= 2) points = Array.from(flat);
    else {
      // Mirrored, as a solution may come out (the most of it turned over), it is turned round; then scaled to the area the island had.
      const mirror = signedArea(solid, now) < 0 ? -1 : 1;
      const was = fullArea(solid, before), made = fullArea(solid, now);
      points = vertices.flatMap((vertex) => { const [u, v] = now(vertex); return [mirror * u, v]; });
      const [u0, u1] = box(points, 0), [v0, v1] = box(points, 1);
      const grow = was > 1e-12 && made > 1e-30 ? Math.sqrt(was / made) : 1 / Math.max(1e-12, u1 - u0, v1 - v0);
      points = smallestBox(points.map((value) => value * grow));
      const pin = held[0];
      if (pin !== undefined) {
        // Placed with its pinned vertex where it was.
        const [u, v] = before(pin), at = index.get(pin)!;
        shiftU = u - points[at * 2]!;
        shiftV = v - points[at * 2 + 1]!;
      } else {
        // Placed with the middle of its box where the middle of the island's box was.
        const old = vertices.flatMap((vertex) => before(vertex));
        const [ou0, ou1] = box(old, 0), [ov0, ov1] = box(old, 1), [nu0, nu1] = box(points, 0), [nv0, nv1] = box(points, 1);
        shiftU = (ou0 + ou1) / 2 - (nu0 + nu1) / 2;
        shiftV = (ov0 + ov1) / 2 - (nv0 + nv1) / 2;
      }
    }
    // Only the island's own corners move: a vertex it shares with another island at a point stays there for that one.
    vertices.forEach((vertex, at) => {
      for (const corner of topology.corners[vertex]!) {
        if (topology.islandOf[topology.faceOf[corner]!] !== island) continue;
        out[corner * 2] = points[at * 2]! + shiftU;
        out[corner * 2 + 1] = points[at * 2 + 1]! + shiftV;
      }
    });
    // Faces turned over: where too few seams let the surface open, it folds over itself there.
    for (const triangle of solid) if (signedArea([triangle], (vertex) => [points[index.get(vertex)! * 2]!, points[index.get(vertex)! * 2 + 1]!]) < 0) folded += 1;
    changed = true;
  }
  return { ...(changed ? { uvs: out } : {}), closed, folded, large };
}
