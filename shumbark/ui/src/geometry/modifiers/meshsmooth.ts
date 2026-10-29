/**
 * MeshSmooth: Catmull-Clark subdivision of the polygon mesh. Every n-gon becomes n quads per iteration and
 * the surface relaxes towards a smooth limit; open borders follow the boundary rules and their corners stay put.
 */
import { faceCount, vertexCount, type PolyMesh } from "../mesh/polymesh";

/** Faces one result may have; iterations stop before passing it. */
export const MAX_SMOOTH_FACES = 1_000_000;

/** Up to `iterations` rounds of subdivision; `applied` says how many fitted under the face limit. */
export function meshSmooth(mesh: PolyMesh, iterations: number, smoothResult: boolean, limit = MAX_SMOOTH_FACES): { mesh: PolyMesh; applied: number } {
  let current = mesh;
  let applied = 0;
  // Each round turns every face corner into a quad, so the next face count is today's corner count.
  while (applied < iterations && current.faceVertices.length > 0 && current.faceVertices.length <= limit) {
    current = subdivide(current, smoothResult);
    applied += 1;
  }
  return { mesh: current, applied };
}

function subdivide(mesh: PolyMesh, smoothResult: boolean): PolyMesh {
  const vertices = vertexCount(mesh), faces = faceCount(mesh);
  const { positions: p, faceStarts: starts, faceVertices: corners } = mesh;
  const next = (corner: number, face: number) => (corner + 1 === starts[face + 1]! ? starts[face]! : corner + 1);

  // Edges with their end vertices and the faces on either side.
  const edgeOf = new Map<number, number>();
  const ends: number[] = [];
  const sides: number[] = [];
  const cornerEdge = new Uint32Array(corners.length);
  for (let face = 0; face < faces; face += 1) {
    for (let corner = starts[face]!; corner < starts[face + 1]!; corner += 1) {
      const a = corners[corner]!, b = corners[next(corner, face)]!;
      const key = Math.min(a, b) * vertices + Math.max(a, b);
      let edge = edgeOf.get(key);
      if (edge === undefined) {
        edge = ends.length / 2;
        edgeOf.set(key, edge);
        ends.push(a, b);
        sides.push(face, -1, 0);
      } else if (sides[edge * 3 + 1] === -1) {
        sides[edge * 3 + 1] = face;
      }
      sides[edge * 3 + 2]! += 1;
      cornerEdge[corner] = edge;
    }
  }
  const edges = ends.length / 2;

  const facePoints = new Float64Array(faces * 3);
  for (let face = 0; face < faces; face += 1) {
    const count = starts[face + 1]! - starts[face]!;
    for (let corner = starts[face]!; corner < starts[face + 1]!; corner += 1) {
      for (let axis = 0; axis < 3; axis += 1) facePoints[face * 3 + axis]! += p[corners[corner]! * 3 + axis]! / count;
    }
  }

  // An edge between exactly two faces is smooth; any other edge is a border and keeps to its midpoint.
  const border = (edge: number) => sides[edge * 3 + 2] !== 2;
  const edgePoints = new Float64Array(edges * 3);
  for (let edge = 0; edge < edges; edge += 1) {
    const a = ends[edge * 2]!, b = ends[edge * 2 + 1]!;
    for (let axis = 0; axis < 3; axis += 1) {
      const mid = (p[a * 3 + axis]! + p[b * 3 + axis]!) / 2;
      edgePoints[edge * 3 + axis] = border(edge) ? mid : (mid + (facePoints[sides[edge * 3]! * 3 + axis]! + facePoints[sides[edge * 3 + 1]! * 3 + axis]!) / 2) / 2;
    }
  }

  // Per vertex: the face points and edge midpoints around it, and its border neighbours.
  const faceSum = new Float64Array(vertices * 3), faceN = new Uint32Array(vertices);
  const edgeSum = new Float64Array(vertices * 3), edgeN = new Uint32Array(vertices);
  const borderSum = new Float64Array(vertices * 3), borderN = new Uint32Array(vertices);
  for (let face = 0; face < faces; face += 1) {
    for (let corner = starts[face]!; corner < starts[face + 1]!; corner += 1) {
      const vertex = corners[corner]!;
      faceN[vertex]! += 1;
      for (let axis = 0; axis < 3; axis += 1) faceSum[vertex * 3 + axis]! += facePoints[face * 3 + axis]!;
    }
  }
  for (let edge = 0; edge < edges; edge += 1) {
    const a = ends[edge * 2]!, b = ends[edge * 2 + 1]!;
    for (const [from, to] of [[a, b], [b, a]] as const) {
      edgeN[from]! += 1;
      for (let axis = 0; axis < 3; axis += 1) edgeSum[from * 3 + axis]! += (p[from * 3 + axis]! + p[to * 3 + axis]!) / 2;
      if (border(edge)) {
        borderN[from]! += 1;
        for (let axis = 0; axis < 3; axis += 1) borderSum[from * 3 + axis]! += p[to * 3 + axis]!;
      }
    }
  }

  const out = new Float32Array((vertices + edges + faces) * 3);
  for (let vertex = 0; vertex < vertices; vertex += 1) {
    const n = edgeN[vertex]!;
    for (let axis = 0; axis < 3; axis += 1) {
      const own = p[vertex * 3 + axis]!;
      let value = own;
      // A border vertex in only one face is a corner of the opening and stays where it is.
      if (borderN[vertex] === 2 && faceN[vertex]! > 1) value = 0.75 * own + 0.125 * borderSum[vertex * 3 + axis]!;
      else if (borderN[vertex] === 0 && n >= 3 && faceN[vertex]! > 0) {
        value = (faceSum[vertex * 3 + axis]! / faceN[vertex]! + (2 * edgeSum[vertex * 3 + axis]!) / n + (n - 3) * own) / n;
      }
      out[vertex * 3 + axis] = value;
    }
  }
  out.set(edgePoints, vertices * 3);
  out.set(facePoints, (vertices + edges) * 3);

  const quadStarts = new Uint32Array(corners.length + 1);
  const quads = new Uint32Array(corners.length * 4);
  const smoothing = new Uint32Array(corners.length);
  const ids = mesh.materialIds ? new Uint32Array(corners.length) : undefined;
  let at = 0;
  for (let face = 0; face < faces; face += 1) {
    const start = starts[face]!, end = starts[face + 1]!;
    for (let corner = start; corner < end; corner += 1) {
      const previous = corner === start ? end - 1 : corner - 1;
      // Vertex, the edge after it, the face centre and the edge before it: counter-clockwise like the face.
      quads.set([corners[corner]!, vertices + cornerEdge[corner]!, vertices + edges + face, vertices + cornerEdge[previous]!], at * 4);
      smoothing[at] = smoothResult ? 1 : mesh.smoothing[face]!;
      if (ids) ids[at] = mesh.materialIds![face]!;
      at += 1;
      quadStarts[at] = at * 4;
    }
  }
  return { positions: out, faceStarts: quadStarts, faceVertices: quads, smoothing, ...(ids ? { materialIds: ids } : {}) };
}
