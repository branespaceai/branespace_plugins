/**
 * Closing seams in a mapping. Weld Selected brings the selected UV vertices of each model vertex together at
 * their middle. Stitch Selected brings each selected open edge's sister (the open edge across the seam, along the
 * same model edge) to it: the sister's island turns, scales and moves as one, fitted to every selected edge the
 * two islands share, then the seam's vertices weld. Where both sides of a seam lie in one island, its vertices
 * weld where they meet halfway. Each returns new coordinates, or undefined when there was nothing to close.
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
  // Each pass closes the seam between one pair of islands; the stitched edges are then shared and drop out.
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
    const islandSize = (island: number) => topology.islandOf.reduce((total, item) => total + (item === island ? 1 : 0), 0);
    // The first selected edge with a sister fixes the two islands; every selected edge between them joins in.
    let pair: { keep: number; move: number } | undefined;
    const matches: { keep: number; move: number }[] = [];
    for (const edge of selected) {
      const sister = open.get(modelEdge(mesh, topology, topology.edges[edge]!))!.find((other) => other !== edge);
      if (sister === undefined) continue;
      let keep = islandOfEdge(edge), move = islandOfEdge(sister);
      if (selected.has(sister) && keep !== move && islandSize(move) > islandSize(keep)) [keep, move] = [move, keep];
      if (!pair) pair = { keep, move };
      const [here, there] = keep === islandOfEdge(edge) ? [edge, sister] : [sister, edge];
      if (pair.keep !== keep || pair.move !== move) continue;
      const a = topology.edges[here]!, b = topology.edges[there]!;
      const sameEnds = topology.modelVertex[a.a] === topology.modelVertex[b.a];
      matches.push({ keep: a.a, move: sameEnds ? b.a : b.b }, { keep: a.b, move: sameEnds ? b.b : b.a });
    }
    if (!pair) return current === uvs ? undefined : current;
    const out = current.slice();
    if (pair.keep === pair.move) {
      for (const { keep, move } of matches) {
        const [ku, kv] = vertexPoint(topology, current, keep), [mu, mv] = vertexPoint(topology, current, move);
        place(out, topology, keep, (ku + mu) / 2, (kv + mv) / 2);
        place(out, topology, move, (ku + mu) / 2, (kv + mv) / 2);
      }
    } else {
      const fit = similarity(matches.flatMap(({ move }) => vertexPoint(topology, current, move)), matches.flatMap(({ keep }) => vertexPoint(topology, current, keep)));
      const moving = new Set<number>();
      topology.vertexOf.forEach((vertex, corner) => { if (topology.islandOf[topology.faceOf[corner]!] === pair!.move) moving.add(vertex); });
      for (const vertex of moving) place(out, topology, vertex, ...fit(...vertexPoint(topology, current, vertex)));
      for (const { keep, move } of matches) place(out, topology, move, ...vertexPoint(topology, current, keep));
    }
    current = out;
  }
  return current === uvs ? undefined : current;
}
