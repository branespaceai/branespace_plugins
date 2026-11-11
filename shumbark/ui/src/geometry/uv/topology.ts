/**
 * Unwrap UVW's sub-objects, found from the coordinates alone, so every edit only ever changes coordinates. A UV
 * vertex is the corners of one model vertex that sit at the same point; where a model vertex's corners sit
 * apart, the mapping has a seam there. A UV edge joins two UV vertices along face edges: shared when the faces
 * on both sides agree, open (a seam, or the model's own border) when only one face runs along it. A corner edge,
 * named by its first corner, runs from that corner to the next one of its face. Islands are the faces joined
 * across shared UV edges.
 */
import { faceCount, type PolyMesh } from "../mesh/polymesh";
import { faceCorners } from "./unwrap";

export interface UvEdge {
  /** Its UV vertices, the lower first. */
  readonly a: number;
  readonly b: number;
  /** The corner edges along it: one when open, two (or more on a non-manifold model) when shared. */
  readonly sides: readonly number[];
}
export interface UvTopology {
  /** The face of each corner, and the corner after it in that face. */
  readonly faceOf: Int32Array;
  readonly nextOf: Int32Array;
  /** The UV vertex of each corner, each UV vertex's corners, and the model vertex they belong to. */
  readonly vertexOf: Int32Array;
  readonly corners: readonly (readonly number[])[];
  readonly modelVertex: Int32Array;
  readonly edges: readonly UvEdge[];
  /** The UV edge of each corner edge. */
  readonly edgeOf: Int32Array;
  /** The island of each face, and how many islands there are. */
  readonly islandOf: Int32Array;
  readonly islands: number;
}

/** Coordinates that round to the same 1/100,000 are one point. */
const GRID = 1e5;

const cache = new WeakMap<Float32Array, { mesh: PolyMesh; topology: UvTopology }>();

/** The sub-objects of `uvs` on `mesh` (the same object while both stay the same). */
export function uvTopology(mesh: PolyMesh, uvs: Float32Array): UvTopology {
  const known = cache.get(uvs);
  if (known && known.mesh === mesh) return known.topology;
  const count = mesh.faceVertices.length;
  const faceOf = new Int32Array(count), nextOf = new Int32Array(count);
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    for (let corner = start; corner < end; corner += 1) { faceOf[corner] = face; nextOf[corner] = corner + 1 < end ? corner + 1 : start; }
  }
  const vertexOf = new Int32Array(count);
  const corners: number[][] = [];
  const modelVertices: number[] = [];
  const byPoint = new Map<string, number>();
  for (let corner = 0; corner < count; corner += 1) {
    const vertex = mesh.faceVertices[corner]!;
    const key = `${vertex}:${Math.round(uvs[corner * 2]! * GRID)}:${Math.round(uvs[corner * 2 + 1]! * GRID)}`;
    let at = byPoint.get(key);
    if (at === undefined) { at = corners.length; byPoint.set(key, at); corners.push([]); modelVertices.push(vertex); }
    corners[at]!.push(corner);
    vertexOf[corner] = at;
  }
  const edges: { a: number; b: number; sides: number[] }[] = [];
  const edgeOf = new Int32Array(count);
  const byEnds = new Map<number, number>();
  const vertices = corners.length;
  for (let corner = 0; corner < count; corner += 1) {
    const p = vertexOf[corner]!, q = vertexOf[nextOf[corner]!]!;
    const a = Math.min(p, q), b = Math.max(p, q);
    const key = a * vertices + b;
    let at = byEnds.get(key);
    if (at === undefined) { at = edges.length; byEnds.set(key, at); edges.push({ a, b, sides: [] }); }
    edges[at]!.sides.push(corner);
    edgeOf[corner] = at;
  }
  // Islands: faces joined across shared UV edges, by union-find.
  const parent = Int32Array.from({ length: faceCount(mesh) }, (_, face) => face);
  const root = (face: number): number => { let at = face; while (parent[at] !== at) { parent[at] = parent[parent[at]!]!; at = parent[at]!; } return at; };
  for (const edge of edges) for (let side = 1; side < edge.sides.length; side += 1) {
    const x = root(faceOf[edge.sides[0]!]!), y = root(faceOf[edge.sides[side]!]!);
    if (x !== y) parent[Math.max(x, y)] = Math.min(x, y);
  }
  const islandOf = new Int32Array(faceCount(mesh));
  const numbering = new Map<number, number>();
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const top = root(face);
    let island = numbering.get(top);
    if (island === undefined) { island = numbering.size; numbering.set(top, island); }
    islandOf[face] = island;
  }
  const topology: UvTopology = {
    faceOf, nextOf, vertexOf, corners, modelVertex: Int32Array.from(modelVertices), edges, edgeOf, islandOf, islands: numbering.size,
  };
  cache.set(uvs, { mesh, topology });
  return topology;
}

/** Where a UV vertex sits. */
export const vertexPoint = (topology: UvTopology, uvs: Float32Array, vertex: number): [number, number] => {
  const corner = topology.corners[vertex]![0]!;
  return [uvs[corner * 2]!, uvs[corner * 2 + 1]!];
};

/** Whether a UV edge is open: a seam or the model's border, run along by one face only. */
export const isOpen = (edge: UvEdge) => edge.sides.length === 1;

/** The UV vertices of a selection of corners (vertex level) or of corner edges' two ends (edge level). */
export function verticesOf(topology: UvTopology, level: "vertex" | "edge", items: Iterable<number>): Set<number> {
  const out = new Set<number>();
  for (const item of items) {
    out.add(topology.vertexOf[item]!);
    if (level === "edge") out.add(topology.vertexOf[topology.nextOf[item]!]!);
  }
  return out;
}

/** Every corner of the given UV vertices. */
export function cornersOf(topology: UvTopology, vertices: Iterable<number>): number[] {
  const out: number[] = [];
  for (const vertex of vertices) out.push(...topology.corners[vertex]!);
  return out;
}

/** The sub-object level Edit UVWs selects at. A vertex selection is kept as corners and an edge selection as corner
 * edges, which stay put however the coordinates change (UV vertices are numbered afresh after a weld). */
export type UvLevel = "vertex" | "edge" | "face";

/**
 * The corners a selection at `level` moves: every corner of its UV vertices (vertex), of its edges' ends (edge), so
 * what shares them follows; and a face selection's own corners only, so moved faces come away from the rest.
 */
export function movingCorners(mesh: PolyMesh, topology: UvTopology, level: UvLevel, items: Iterable<number>): number[] {
  return level === "face" ? faceCorners(mesh, items) : cornersOf(topology, verticesOf(topology, level, items));
}

/** A selection at `from` as the same part of the mapping at `to`: a face counts when all its vertices or edges do. */
export function convertSelection(mesh: PolyMesh, topology: UvTopology, from: UvLevel, to: UvLevel, items: Iterable<number>): Set<number> {
  if (from === to) return new Set(items);
  if (to === "vertex") return new Set(cornersOf(topology, verticesOf(topology, from === "face" ? "vertex" : from, from === "face" ? faceCorners(mesh, items) : items)));
  if (from === "face") return new Set(faceCorners(mesh, items));
  const vertices = verticesOf(topology, from, items);
  const edges = new Set([...items].map((side) => topology.edgeOf[side]!));
  // A corner edge counts with both its ends (from vertices) or with its UV edge (from edges).
  const sideIn = (side: number) => (from === "vertex"
    ? vertices.has(topology.vertexOf[side]!) && vertices.has(topology.vertexOf[topology.nextOf[side]!]!) : edges.has(topology.edgeOf[side]!));
  const sides = Array.from({ length: topology.vertexOf.length }, (_, side) => side).filter(sideIn);
  if (to === "edge") return new Set(sides);
  const chosen = new Set(sides);
  const faces = new Set<number>();
  for (let face = 0; face + 1 < mesh.faceStarts.length; face += 1) {
    let all = true;
    for (let corner = mesh.faceStarts[face]!; all && corner < mesh.faceStarts[face + 1]!; corner += 1) all = chosen.has(corner);
    if (all) faces.add(face);
  }
  return faces;
}

/** The faces of the islands that hold any of `faces`: Select Element. */
export function islandFaces(topology: UvTopology, faces: Iterable<number>): Set<number> {
  const islands = new Set<number>();
  for (const face of faces) islands.add(topology.islandOf[face]!);
  const out = new Set<number>();
  topology.islandOf.forEach((island, face) => { if (islands.has(island)) out.add(face); });
  return out;
}

const segmentDistance = (pu: number, pv: number, au: number, av: number, bu: number, bv: number) => {
  const du = bu - au, dv = bv - av, length = du * du + dv * dv;
  const t = length > 0 ? Math.min(1, Math.max(0, ((pu - au) * du + (pv - av) * dv) / length)) : 0;
  return Math.hypot(pu - (au + t * du), pv - (av + t * dv));
};

/** The UV vertex nearest (`u`, `v`) within `reach`, if any. */
export function vertexAt(topology: UvTopology, uvs: Float32Array, u: number, v: number, reach: number): number | undefined {
  let best: number | undefined, nearest = reach;
  topology.corners.forEach((_, vertex) => {
    const [pu, pv] = vertexPoint(topology, uvs, vertex);
    const distance = Math.hypot(pu - u, pv - v);
    if (distance <= nearest) { nearest = distance; best = vertex; }
  });
  return best;
}

/** The UV edge nearest (`u`, `v`) within `reach`, if any. */
export function edgeAt(topology: UvTopology, uvs: Float32Array, u: number, v: number, reach: number): number | undefined {
  let best: number | undefined, nearest = reach;
  topology.edges.forEach((edge, index) => {
    const [au, av] = vertexPoint(topology, uvs, edge.a), [bu, bv] = vertexPoint(topology, uvs, edge.b);
    const distance = segmentDistance(u, v, au, av, bu, bv);
    if (distance <= nearest) { nearest = distance; best = index; }
  });
  return best;
}

export interface UvRegion { readonly minU: number; readonly minV: number; readonly maxU: number; readonly maxV: number }
const inside = (region: UvRegion, [u, v]: readonly [number, number]) => u >= region.minU && u <= region.maxU && v >= region.minV && v <= region.maxV;

/** The UV vertices inside a box of coordinates. */
export const verticesIn = (topology: UvTopology, uvs: Float32Array, region: UvRegion): number[] =>
  topology.corners.flatMap((_, vertex) => (inside(region, vertexPoint(topology, uvs, vertex)) ? [vertex] : []));

/** The UV edges with both ends inside a box of coordinates. */
export const edgesIn = (topology: UvTopology, uvs: Float32Array, region: UvRegion): number[] =>
  topology.edges.flatMap((edge, index) => (inside(region, vertexPoint(topology, uvs, edge.a)) && inside(region, vertexPoint(topology, uvs, edge.b)) ? [index] : []));
