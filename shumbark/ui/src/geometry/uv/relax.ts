/**
 * Relax: UV vertices move so the edges between them take lengths in step with the model's, which evens out
 * stretching. Each island keeps its overall scale (its edges' total length in coordinates over their total on
 * the model), so an edge's length to aim for is its model length times that scale. A face of up to eight corners
 * also holds its diagonals at their lengths, which keeps it from folding over (rows of faces would otherwise
 * buckle into zigzags where they shrink). Each pass moves a vertex Amount of the way to the middle of where its
 * springs would put it; vertices on open edges stay put with Keep Boundary Points Fixed, and pinned ones always.
 * Only the chosen UV vertices move, or all of them when none are chosen.
 */
import type { PolyMesh } from "../mesh/polymesh";
import { isOpen, uvTopology } from "./topology";

export const MAX_RELAX_ITERATIONS = 1000;

export interface RelaxOptions {
  readonly iterations: number;
  /** How far each pass moves a vertex towards its relaxed place, from 0 to 1. */
  readonly amount: number;
  readonly keepBoundary: boolean;
  /** The UV vertices that may move; all of them when absent. */
  readonly vertices?: Iterable<number>;
  /** UV vertices that stay where they are (pinned ones). */
  readonly fixed?: Iterable<number>;
}

export function relaxVertices(mesh: PolyMesh, uvs: Float32Array, options: RelaxOptions): Float32Array {
  const topology = uvTopology(mesh, uvs);
  const count = topology.corners.length;
  const at = new Float64Array(count * 2);
  topology.corners.forEach((corners, vertex) => { at[vertex * 2] = uvs[corners[0]! * 2]!; at[vertex * 2 + 1] = uvs[corners[0]! * 2 + 1]!; });
  // Each island's scale, from the edges it holds.
  const island = (edge: (typeof topology.edges)[number]) => topology.islandOf[topology.faceOf[edge.sides[0]!]!]!;
  const model = (vertex: number) => topology.modelVertex[vertex]! * 3;
  const modelLength = (a: number, b: number) =>
    Math.hypot(mesh.positions[model(a)]! - mesh.positions[model(b)]!, mesh.positions[model(a) + 1]! - mesh.positions[model(b) + 1]!, mesh.positions[model(a) + 2]! - mesh.positions[model(b) + 2]!);
  const mapped = new Float64Array(topology.islands), real = new Float64Array(topology.islands);
  for (const edge of topology.edges) {
    mapped[island(edge)] += Math.hypot(at[edge.a * 2]! - at[edge.b * 2]!, at[edge.a * 2 + 1]! - at[edge.b * 2 + 1]!);
    real[island(edge)] += modelLength(edge.a, edge.b);
  }
  const neighbours: { other: number; rest: number }[][] = Array.from({ length: count }, () => []);
  const boundary = new Uint8Array(count);
  const scaleOf = (islandIndex: number) => (real[islandIndex]! > 1e-12 ? mapped[islandIndex]! / real[islandIndex]! : 0);
  const spring = (a: number, b: number, scale: number) => {
    const rest = modelLength(a, b) * scale;
    neighbours[a]!.push({ other: b, rest });
    neighbours[b]!.push({ other: a, rest });
  };
  for (const edge of topology.edges) {
    if (edge.a === edge.b) continue;
    spring(edge.a, edge.b, scaleOf(island(edge)));
    if (isOpen(edge)) { boundary[edge.a] = 1; boundary[edge.b] = 1; }
  }
  for (let face = 0; face + 1 < mesh.faceStarts.length; face += 1) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    if (end - start < 4 || end - start > 8) continue;
    const scale = scaleOf(topology.islandOf[face]!);
    // Every pair of corners that is not an edge: the face's diagonals.
    for (let i = start; i < end; i += 1) for (let j = i + 2; j < end; j += 1) {
      if (i === start && j === end - 1) continue;
      const a = topology.vertexOf[i]!, b = topology.vertexOf[j]!;
      if (a !== b) spring(a, b, scale);
    }
  }
  const chosen = options.vertices ? new Set(options.vertices) : undefined, fixed = new Set(options.fixed ?? []);
  const moving = Array.from({ length: count }, (_, vertex) => vertex)
    .filter((vertex) => (!chosen || chosen.has(vertex)) && !fixed.has(vertex) && !(options.keepBoundary && boundary[vertex]) && neighbours[vertex]!.length > 0);
  const amount = Math.min(1, Math.max(0, options.amount));
  const next = new Float64Array(at);
  for (let pass = 0; pass < Math.min(MAX_RELAX_ITERATIONS, Math.max(0, Math.round(options.iterations))); pass += 1) {
    for (const vertex of moving) {
      let u = 0, v = 0, weight = 0;
      for (const { other, rest } of neighbours[vertex]!) {
        const du = at[vertex * 2]! - at[other * 2]!, dv = at[vertex * 2 + 1]! - at[other * 2 + 1]!;
        const length = Math.hypot(du, dv);
        if (length < 1e-12) continue;
        u += at[other * 2]! + (du / length) * rest;
        v += at[other * 2 + 1]! + (dv / length) * rest;
        weight += 1;
      }
      if (weight === 0) continue;
      next[vertex * 2] = at[vertex * 2]! + amount * (u / weight - at[vertex * 2]!);
      next[vertex * 2 + 1] = at[vertex * 2 + 1]! + amount * (v / weight - at[vertex * 2 + 1]!);
    }
    at.set(next);
  }
  const out = uvs.slice();
  topology.corners.forEach((corners, vertex) => {
    for (const corner of corners) { out[corner * 2] = at[vertex * 2]!; out[corner * 2 + 1] = at[vertex * 2 + 1]!; }
  });
  return out;
}
