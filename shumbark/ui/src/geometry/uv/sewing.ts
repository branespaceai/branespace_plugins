/**
 * Closing and opening seams in a mapping. Weld Selected brings the selected UV vertices of each model vertex
 * together at their middle. Stitch Selected brings each selected open edge's sister (the open edge across the seam,
 * along the same model edge) to it: the sister's island turns, scales and moves as one, fitted to every selected
 * edge the two islands share, then the seam's vertices weld. Where both sides of a seam lie in one island, its
 * vertices weld where they meet halfway. Break Selected opens seams along shared edges. Each returns new
 * coordinates, or undefined when there was nothing to do.
 */
import type { PolyMesh } from "../mesh/polymesh";
import { isOpen, uvTopology, vertexPoint, type UvEdge, type UvTopology } from "./topology";

const place = (out: Float32Array, topology: UvTopology, vertex: number, u: number, v: number) => {
  for (const corner of topology.corners[vertex]!) { out[corner * 2] = u; out[corner * 2 + 1] = v; }
};

/** Weld Selected: the selected UV vertices of each model vertex meet at their middle. */
export function weldVertices(mesh: PolyMesh, uvs: Float32Array, vertices: Iterable<number>): Float32Array | undefined {
  const topology = uvTopology(mesh, uvs);
  const groups = new Map<number, number[]>();
  for (const vertex of vertices) {
    const model = topology.modelVertex[vertex]!;
    groups.set(model, [...(groups.get(model) ?? []), vertex]);
  }
  const out = uvs.slice();
  let welded = false;
  for (const group of groups.values()) {
    if (group.length < 2) continue;
    let u = 0, v = 0;
    for (const vertex of group) { const [pu, pv] = vertexPoint(topology, uvs, vertex); u += pu / group.length; v += pv / group.length; }
    for (const vertex of group) place(out, topology, vertex, u, v);
    welded = true;
  }
  return welded ? out : undefined;
}

/** How far Break moves each side of a cut towards its own faces: ten times the grid that tells points apart. */
const BREAK_GAP = 1e-4;

/**
 * Break Selected: the selected shared edges become seams. At each UV vertex along them, the faces round it fall
 * into fans that the selected edges part; each fan's corners move apart from the others' (BREAK_GAP towards its
 * own faces, each later fan a gap further, so fans folded over each other part too), as UV vertices are told apart by
 * where they stand. Where a vertex's faces stay one fan (at the far end of a cut ending inside the island) they stay
 * joined; undefined when nothing parts at all.
 */
export function breakEdges(mesh: PolyMesh, uvs: Float32Array, sides: Iterable<number>): Float32Array | undefined {
  const topology = uvTopology(mesh, uvs);
  const cut = new Set([...sides].map((side) => topology.edgeOf[side]!).filter((edge) => !isOpen(topology.edges[edge]!)));
  const touched = new Map<number, number[]>();
  for (const edge of cut) for (const end of [topology.edges[edge]!.a, topology.edges[edge]!.b]) touched.set(end, []);
  topology.edges.forEach((edge, index) => { touched.get(edge.a)?.push(index); touched.get(edge.b)?.push(index); });
  const middle = (face: number): [number, number] => {
    let u = 0, v = 0;
    const from = mesh.faceStarts[face]!, to = mesh.faceStarts[face + 1]!;
    for (let corner = from; corner < to; corner += 1) { u += uvs[corner * 2]! / (to - from); v += uvs[corner * 2 + 1]! / (to - from); }
    return [u, v];
  };
  const out = uvs.slice();
  let parted = false;
  for (const [vertex, around] of touched) {
    const corners = topology.corners[vertex]!;
    // The corners round the vertex, joined across each uncut shared edge there (a corner edge's corner at the vertex
    // is its own first corner or the next one).
    const parent = corners.map((_, index) => index);
    const root = (index: number): number => (parent[index] === index ? index : (parent[index] = root(parent[index]!)));
    const slot = new Map(corners.map((corner, index) => [corner, index]));
    for (const edge of around) {
      if (cut.has(edge) || isOpen(topology.edges[edge]!)) continue;
      const ends = topology.edges[edge]!.sides.map((side) => slot.get(topology.vertexOf[side] === vertex ? side : topology.nextOf[side]!)!);
      for (const end of ends.slice(1)) parent[root(end)] = root(ends[0]!);
    }
    const fans = new Map<number, number[]>();
    corners.forEach((corner, index) => fans.set(root(index), [...(fans.get(root(index)) ?? []), corner]));
    if (fans.size < 2) continue;
    const [u, v] = vertexPoint(topology, uvs, vertex);
    [...fans.values()].forEach((fan, index) => {
      let du = 0, dv = 0;
      for (const corner of fan) { const [mu, mv] = middle(topology.faceOf[corner]!); du += mu - u; dv += mv - v; }
      const length = Math.hypot(du, dv);
      const [su, sv] = length > 1e-12 ? [du / length, dv / length] : [Math.cos(index), Math.sin(index)];
      // Each later fan a gap further, so fans on one side of each other (a layout folded over itself) part too.
      const gap = BREAK_GAP * (index + 1);
      for (const corner of fan) { out[corner * 2] = u + gap * su; out[corner * 2 + 1] = v + gap * sv; }
    });
    parted = true;
  }
  // Something parted only where the cut made more UV vertices.
  return parted && uvTopology(mesh, out).corners.length > topology.corners.length ? out : undefined;
}

/** The model edge an UV edge runs along, as one number. */
const modelEdge = (mesh: PolyMesh, topology: UvTopology, edge: UvEdge) => {
  const p = topology.modelVertex[edge.a]!, q = topology.modelVertex[edge.b]!;
  return Math.min(p, q) * (mesh.positions.length / 3) + Math.max(p, q);
};

/** A turn, uniform scale and move taking the points `from` onto `to` as nearly as can be (both [u, v, u, v, …]). */
function similarity(from: readonly number[], to: readonly number[]): (u: number, v: number) => [number, number] {
  const n = from.length / 2;
  let fu = 0, fv = 0, tu = 0, tv = 0;
  for (let index = 0; index < n; index += 1) { fu += from[index * 2]! / n; fv += from[index * 2 + 1]! / n; tu += to[index * 2]! / n; tv += to[index * 2 + 1]! / n; }
  let dot = 0, cross = 0, size = 0;
  for (let index = 0; index < n; index += 1) {
    const pu = from[index * 2]! - fu, pv = from[index * 2 + 1]! - fv, qu = to[index * 2]! - tu, qv = to[index * 2 + 1]! - tv;
    dot += pu * qu + pv * qv; cross += pu * qv - pv * qu; size += pu * pu + pv * pv;
  }
  // One point (or points on top of each other) only says where to move.
  const a = size > 1e-18 ? dot / size : 1, b = size > 1e-18 ? cross / size : 0;
  return (u, v) => [tu + a * (u - fu) - b * (v - fv), tv + b * (u - fu) + a * (v - fv)];
}

/** Stitch Selected for the open edges along the selected corner edges (see the module comment). */
export function stitchEdges(mesh: PolyMesh, uvs: Float32Array, sides: Iterable<number>): Float32Array | undefined {
  const chosen = [...new Set(sides)];
  let current = uvs;
  // Each pass closes the seams between pairs of islands, no island in two pairs, so they all close at once; the
  // stitched edges are then shared and drop out, and the joined islands pair up again in the next pass.
  for (let pass = 0; pass <= chosen.length; pass += 1) {
    const topology = uvTopology(mesh, current);
    const open = new Map<number, number[]>();
    topology.edges.forEach((edge, index) => {
      if (!isOpen(edge)) return;
      const key = modelEdge(mesh, topology, edge);
      open.set(key, [...(open.get(key) ?? []), index]);
    });
    const selected = new Set(chosen.map((side) => topology.edgeOf[side]!).filter((edge) => isOpen(topology.edges[edge]!)));
    const islandOfEdge = (edge: number) => topology.islandOf[topology.faceOf[topology.edges[edge]!.sides[0]!]!]!;
    const sizes = new Map<number, number>();
    for (const island of topology.islandOf) sizes.set(island, (sizes.get(island) ?? 0) + 1);
    // The first selected edge between two islands not yet paired pairs them; every selected edge between them joins in.
    const pairs = new Map<string, { keep: number; move: number; matches: { keep: number; move: number }[] }>();
    const paired = new Set<number>();
    for (const edge of selected) {
      const sister = open.get(modelEdge(mesh, topology, topology.edges[edge]!))!.find((other) => other !== edge);
      if (sister === undefined) continue;
      let keep = islandOfEdge(edge), move = islandOfEdge(sister);
      if (selected.has(sister) && keep !== move && sizes.get(move)! > sizes.get(keep)!) [keep, move] = [move, keep];
      let pair = pairs.get(`${keep}/${move}`);
      if (!pair) {
        if (paired.has(keep) || paired.has(move)) continue;
        pair = { keep, move, matches: [] };
        pairs.set(`${keep}/${move}`, pair);
        paired.add(keep).add(move);
      }
      const [here, there] = keep === islandOfEdge(edge) ? [edge, sister] : [sister, edge];
      const a = topology.edges[here]!, b = topology.edges[there]!;
      const sameEnds = topology.modelVertex[a.a] === topology.modelVertex[b.a];
      pair.matches.push({ keep: a.a, move: sameEnds ? b.a : b.b }, { keep: a.b, move: sameEnds ? b.b : b.a });
    }
    if (pairs.size === 0) return current === uvs ? undefined : current;
    const members = new Map<number, Set<number>>();
    for (const { keep, move } of pairs.values()) if (keep !== move) members.set(move, new Set());
    topology.vertexOf.forEach((vertex, corner) => members.get(topology.islandOf[topology.faceOf[corner]!]!)?.add(vertex));
    const out = current.slice();
    for (const pair of pairs.values()) {
      if (pair.keep === pair.move) {
        for (const { keep, move } of pair.matches) {
          const [ku, kv] = vertexPoint(topology, current, keep), [mu, mv] = vertexPoint(topology, current, move);
          place(out, topology, keep, (ku + mu) / 2, (kv + mv) / 2);
          place(out, topology, move, (ku + mu) / 2, (kv + mv) / 2);
        }
        continue;
      }
      const fit = similarity(pair.matches.flatMap(({ move }) => vertexPoint(topology, current, move)), pair.matches.flatMap(({ keep }) => vertexPoint(topology, current, keep)));
      for (const vertex of members.get(pair.move)!) place(out, topology, vertex, ...fit(...vertexPoint(topology, current, vertex)));
      for (const { keep, move } of pair.matches) place(out, topology, move, ...vertexPoint(topology, current, keep));
    }
    current = out;
  }
  return current === uvs ? undefined : current;
}
