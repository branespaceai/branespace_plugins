/**
 * Editable mesh operations: pure functions on the polygon mesh that return new meshes and share the arrays
 * they leave alone. Sub-objects are vertices, edges (named by their two vertices), polygons, and elements
 * (polygons joined through shared vertices). Operations that add polygons append them, so the indices of
 * the polygons they keep stay valid and a selection survives an extrusion.
 */
import { Vector3, type Matrix4 } from "three";
import { faceCount, faceNormal, materialId, vertexCount, type PolyMesh } from "./polymesh";

export type SubLevel = "vertex" | "edge" | "polygon" | "element";

/** An edge as one number: its lower vertex index times 2^24 plus the higher one (meshes stay below 2^24 vertices). */
export const EDGE_BASE = 16_777_216;
export const edgeKey = (a: number, b: number): number => Math.min(a, b) * EDGE_BASE + Math.max(a, b);
export const edgeEnds = (key: number): [number, number] => [Math.floor(key / EDGE_BASE), key % EDGE_BASE];

const corners = (mesh: PolyMesh, face: number) => mesh.faceVertices.subarray(mesh.faceStarts[face]!, mesh.faceStarts[face + 1]!);

/** The vertices a sub-object selection moves, in ascending order. */
export function selectedVertices(mesh: PolyMesh, level: SubLevel, items: ReadonlySet<number>): Uint32Array {
  const chosen = new Set<number>();
  const vertices = vertexCount(mesh), faces = faceCount(mesh);
  for (const item of items) {
    if (level === "vertex") {
      if (item < vertices) chosen.add(item);
    } else if (level === "edge") {
      const [a, b] = edgeEnds(item);
      if (b < vertices) { chosen.add(a); chosen.add(b); }
    } else if (item < faces) {
      for (const vertex of corners(mesh, item)) chosen.add(vertex);
    }
  }
  return Uint32Array.from([...chosen].sort((a, b) => a - b));
}

/** The polygons a selection names: itself at polygon and element level, else those using its vertices or edges. */
export function selectedFaces(mesh: PolyMesh, level: SubLevel, items: ReadonlySet<number>): Set<number> {
  const faces = new Set<number>();
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const ring = corners(mesh, face);
    if (level === "polygon" || level === "element") {
      if (items.has(face)) faces.add(face);
    } else if (level === "vertex") {
      if (ring.some((vertex) => items.has(vertex))) faces.add(face);
    } else if (ring.some((vertex, index) => items.has(edgeKey(vertex, ring[(index + 1) % ring.length]!)))) {
      faces.add(face);
    }
  }
  return faces;
}

/** Move vertices by an object-space matrix. */
export function transformVertices(mesh: PolyMesh, vertices: Uint32Array, matrix: Matrix4): PolyMesh {
  if (vertices.length === 0) return mesh;
  const positions = mesh.positions.slice();
  const point = new Vector3();
  for (const vertex of vertices) point.fromArray(positions, vertex * 3).applyMatrix4(matrix).toArray(positions, vertex * 3);
  return { ...mesh, positions };
}

/** Polygons connected to `face` through shared vertices. */
export function elementFaces(mesh: PolyMesh, face: number): Set<number> {
  const around = facesAround(mesh);
  const element = new Set<number>([face]);
  const queue = [face];
  while (queue.length > 0) {
    for (const vertex of corners(mesh, queue.pop()!)) {
      for (const other of around(vertex)) if (!element.has(other)) { element.add(other); queue.push(other); }
    }
  }
  return element;
}

/** Remove polygons, and the vertices nothing uses any more. */
export function removeFaces(mesh: PolyMesh, faces: ReadonlySet<number>): PolyMesh {
  if (faces.size === 0) return mesh;
  return compact(rebuild(mesh, mesh.positions, (face) => (faces.has(face) ? undefined : [...corners(mesh, face)])));
}

/** Reverse the winding of polygons, which turns their normals around. */
export function flipFaces(mesh: PolyMesh, faces: ReadonlySet<number>): PolyMesh {
  if (faces.size === 0) return mesh;
  return rebuild(mesh, mesh.positions, (face) => {
    const ring = [...corners(mesh, face)];
    return faces.has(face) ? ring.reverse() : ring;
  });
}

/** Split polygons off: `rest` without them, `part` with only them, each without unused vertices. */
export function extractFaces(mesh: PolyMesh, faces: ReadonlySet<number>): { rest: PolyMesh; part: PolyMesh } {
  return {
    rest: removeFaces(mesh, faces),
    part: compact(rebuild(mesh, mesh.positions, (face) => (faces.has(face) ? [...corners(mesh, face)] : undefined))),
  };
}

/**
 * Extrude polygons by `amount` along their normals. Together (group) they move along the normals averaged
 * at each vertex and stay joined; locally each polygon moves along its own normal. New side polygons join
 * the old border to the moved one; the extruded polygons keep their indices.
 */
export function extrudeFaces(mesh: PolyMesh, faces: ReadonlySet<number>, amount: number, local: boolean): PolyMesh {
  if (faces.size === 0) return mesh;
  const regions = local ? [...faces].map((face) => new Set([face])) : [new Set(faces)];
  const positions = [...mesh.positions];
  const rings = new Map<number, number[]>();
  const sides: number[][] = [];
  const sideIds: number[] = [];
  for (const region of regions) {
    // New vertices for the region, along the summed unit normals of its polygons at each vertex.
    const normals = new Map<number, Vector3>();
    for (const face of region) {
      const normal = new Vector3(...faceNormal(mesh, face)).normalize();
      for (const vertex of corners(mesh, face)) normals.set(vertex, (normals.get(vertex) ?? new Vector3()).add(normal));
    }
    const moved = new Map<number, number>();
    for (const [vertex, normal] of normals) {
      normal.normalize();
      moved.set(vertex, positions.length / 3);
      positions.push(mesh.positions[vertex * 3]! + normal.x * amount, mesh.positions[vertex * 3 + 1]! + normal.y * amount, mesh.positions[vertex * 3 + 2]! + normal.z * amount);
    }
    // A border edge runs a -> b in one region polygon and has no b -> a in another.
    const inside = new Set<string>();
    for (const face of region) {
      const ring = corners(mesh, face);
      ring.forEach((vertex, index) => inside.add(`${vertex},${ring[(index + 1) % ring.length]!}`));
    }
    for (const face of region) {
      const ring = [...corners(mesh, face)];
      rings.set(face, ring.map((vertex) => moved.get(vertex)!));
      ring.forEach((a, index) => {
        const b = ring[(index + 1) % ring.length]!;
        if (!inside.has(`${b},${a}`)) { sides.push([a, b, moved.get(b)!, moved.get(a)!]); sideIds.push(materialId(mesh, face)); }
      });
    }
  }
  return rebuild(mesh, new Float32Array(positions), (face) => rings.get(face) ?? [...corners(mesh, face)], sides, sideIds);
}

/**
 * Move the border of a polygon region within its plane: outwards for a positive amount, inwards for a
 * negative one, by mitred offsets so straight borders keep their width. Inner vertices stay where they are.
 */
export function outlineFaces(mesh: PolyMesh, faces: ReadonlySet<number>, amount: number, local: boolean): PolyMesh {
  if (faces.size === 0 || amount === 0) return mesh;
  const positions = mesh.positions.slice();
  const p = (vertex: number) => new Vector3().fromArray(mesh.positions, vertex * 3);
  const regions = local ? [...faces].map((face) => new Set([face])) : [new Set(faces)];
  for (const region of regions) {
    const inside = new Set<string>();
    for (const face of region) {
      const ring = corners(mesh, face);
      ring.forEach((vertex, index) => inside.add(`${vertex},${ring[(index + 1) % ring.length]!}`));
    }
    // Each border vertex gathers the outward in-plane normals of its border edges.
    const outward = new Map<number, Vector3[]>();
    for (const face of region) {
      const normal = new Vector3(...faceNormal(mesh, face)).normalize();
      const ring = corners(mesh, face);
      ring.forEach((a, index) => {
        const b = ring[(index + 1) % ring.length]!;
        if (inside.has(`${b},${a}`)) return;
        const edgeNormal = p(b).sub(p(a)).cross(normal).normalize();
        for (const vertex of [a, b]) outward.set(vertex, [...(outward.get(vertex) ?? []), edgeNormal]);
      });
    }
    for (const [vertex, normals] of outward) {
      const direction = normals.reduce((sum, normal) => sum.add(normal), new Vector3()).normalize();
      const fit = Math.max(0.25, Math.min(...normals.map((normal) => direction.dot(normal))));
      const offset = direction.multiplyScalar(amount / fit);
      positions[vertex * 3]! += offset.x;
      positions[vertex * 3 + 1]! += offset.y;
      positions[vertex * 3 + 2]! += offset.z;
    }
  }
  return { ...mesh, positions };
}

/** Inset: a ring of new polygons inside each region's border, `amount` wide. */
export const insetFaces = (mesh: PolyMesh, faces: ReadonlySet<number>, amount: number, local: boolean): PolyMesh =>
  outlineFaces(extrudeFaces(mesh, faces, 0, local), faces, -amount, local);

/** Bevel: extrude by `height`, then outline the moved polygons by `outline`. */
export const bevelFaces = (mesh: PolyMesh, faces: ReadonlySet<number>, height: number, outline: number, local: boolean): PolyMesh =>
  outlineFaces(extrudeFaces(mesh, faces, height, local), faces, outline, local);

/** Merge chosen vertices that lie within `threshold` of each other, each group at its average position. */
export function weldVertices(mesh: PolyMesh, vertices: Uint32Array, threshold: number): PolyMesh {
  const groups: number[][] = [];
  const cells = new Map<string, number[]>();
  const size = Math.max(threshold, 1e-9);
  const cell = (x: number, y: number, z: number) => `${Math.floor(x / size)},${Math.floor(y / size)},${Math.floor(z / size)}`;
  const assigned = new Map<number, number>();
  for (const vertex of vertices) {
    const [x, y, z] = [mesh.positions[vertex * 3]!, mesh.positions[vertex * 3 + 1]!, mesh.positions[vertex * 3 + 2]!];
    let group: number | undefined;
    // Neighbouring cells hold every earlier vertex close enough to join.
    for (let dx = -1; dx <= 1 && group === undefined; dx += 1) for (let dy = -1; dy <= 1 && group === undefined; dy += 1) for (let dz = -1; dz <= 1 && group === undefined; dz += 1) {
      for (const other of cells.get(cell(x + dx * size, y + dy * size, z + dz * size)) ?? []) {
        if (Math.hypot(x - mesh.positions[other * 3]!, y - mesh.positions[other * 3 + 1]!, z - mesh.positions[other * 3 + 2]!) <= threshold) { group = assigned.get(other); break; }
      }
    }
    if (group === undefined) { group = groups.length; groups.push([]); }
    groups[group]!.push(vertex);
    assigned.set(vertex, group);
    const key = cell(x, y, z);
    cells.set(key, [...(cells.get(key) ?? []), vertex]);
  }
  return merge(mesh, groups.filter((group) => group.length > 1));
}

/** Merge all chosen vertices into one, at their average position. */
export const collapseVertices = (mesh: PolyMesh, vertices: Uint32Array): PolyMesh => (vertices.length > 1 ? merge(mesh, [[...vertices]]) : mesh);

/** Merge each group into its first vertex at the group's average; polygons that collapse below three corners go. */
function merge(mesh: PolyMesh, groups: readonly number[][]): PolyMesh {
  if (groups.length === 0) return mesh;
  const positions = mesh.positions.slice();
  const target = new Map<number, number>();
  for (const group of groups) {
    const keep = group[0]!;
    for (let axis = 0; axis < 3; axis += 1) positions[keep * 3 + axis] = group.reduce((sum, vertex) => sum + mesh.positions[vertex * 3 + axis]!, 0) / group.length;
    for (const vertex of group) target.set(vertex, keep);
  }
  return compact(rebuild(mesh, positions, (face) => {
    const ring = [...corners(mesh, face)].map((vertex) => target.get(vertex) ?? vertex);
    const clean = ring.filter((vertex, index) => vertex !== ring[(index + ring.length - 1) % ring.length]);
    return clean.length >= 3 ? clean : undefined;
  }));
}

/** A new mesh from a per-polygon corner list (undefined drops the polygon), plus appended flat polygons with their material IDs. */
function rebuild(mesh: PolyMesh, positions: Float32Array, ring: (face: number) => readonly number[] | undefined, extra: readonly number[][] = [],
  extraIds: readonly number[] = []): PolyMesh {
  const starts = [0];
  const vertices: number[] = [];
  const smoothing: number[] = [], ids: number[] = [];
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const next = ring(face);
    if (!next) continue;
    vertices.push(...next);
    starts.push(vertices.length);
    smoothing.push(mesh.smoothing[face]!);
    ids.push(materialId(mesh, face));
  }
  extra.forEach((face, index) => {
    vertices.push(...face);
    starts.push(vertices.length);
    smoothing.push(0);
    ids.push(extraIds[index] ?? 1);
  });
  return {
    positions, faceStarts: Uint32Array.from(starts), faceVertices: Uint32Array.from(vertices), smoothing: Uint32Array.from(smoothing),
    ...(ids.some((id) => id !== 1) ? { materialIds: Uint32Array.from(ids) } : {}),
  };
}

/** The polygons given material ID `id`. */
export function setFaceIds(mesh: PolyMesh, faces: ReadonlySet<number>, id: number): PolyMesh {
  if (faces.size === 0) return mesh;
  const ids = Uint32Array.from({ length: faceCount(mesh) }, (_, face) => (faces.has(face) ? id : materialId(mesh, face)));
  return { ...mesh, materialIds: ids };
}

/** The polygons whose material ID is `id`. */
export function facesWithId(mesh: PolyMesh, id: number): Set<number> {
  const faces = new Set<number>();
  for (let face = 0; face < faceCount(mesh); face += 1) if (materialId(mesh, face) === id) faces.add(face);
  return faces;
}

/** Drop vertices no polygon uses, keeping the others in their order. */
export function compact(mesh: PolyMesh): PolyMesh {
  const count = vertexCount(mesh);
  const used = new Uint8Array(count);
  for (const vertex of mesh.faceVertices) used[vertex] = 1;
  if (used.every((flag) => flag === 1)) return mesh;
  const index = new Int32Array(count);
  let next = 0;
  for (let vertex = 0; vertex < count; vertex += 1) index[vertex] = used[vertex] ? next++ : -1;
  const positions = new Float32Array(next * 3);
  for (let vertex = 0; vertex < count; vertex += 1) if (used[vertex]) positions.set(mesh.positions.subarray(vertex * 3, vertex * 3 + 3), index[vertex]! * 3);
  return { ...mesh, positions, faceVertices: mesh.faceVertices.map((vertex) => index[vertex]!) };
}

/** The polygons around each vertex. */
function facesAround(mesh: PolyMesh): (vertex: number) => readonly number[] {
  const lists: number[][] = Array.from({ length: vertexCount(mesh) }, () => []);
  for (let face = 0; face < faceCount(mesh); face += 1) for (const vertex of corners(mesh, face)) lists[vertex]!.push(face);
  return (vertex) => lists[vertex] ?? [];
}
