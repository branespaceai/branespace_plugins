/**
 * The polygon mesh every object evaluates to: shared vertex positions and n-gon faces, each with
 * 3ds Max-style smoothing-group bits. Triangles, visible edges and normals are derived from it, so
 * the wireframe shows polygons rather than the triangulation.
 */
import { Matrix3, ShapeUtils, Vector2, Vector3, type Matrix4 } from "three";

export interface PolyMesh {
  /** x, y, z per vertex. */
  readonly positions: Float32Array;
  /** Face f uses faceVertices[faceStarts[f] .. faceStarts[f + 1]); length is faceCount + 1. */
  readonly faceStarts: Uint32Array;
  /** Vertex indices of each face, counter-clockwise seen from outside. */
  readonly faceVertices: Uint32Array;
  /** Smoothing-group bits per face; faces sharing a bit are smoothed together, 0 is flat. */
  readonly smoothing: Uint32Array;
  /**
   * Mapping coordinates, u and v per face corner. Evaluation adds them (see geometry/mesh/mapping.ts); stored
   * editable meshes never carry them, and changes that alter the faces drop them.
   */
  readonly uvs?: Float32Array;
  /**
   * The material ID of each face, from 1: which sub-material of a Multi/Sub-Object material it shows. Absent
   * means every face is 1; operations that keep, split or add faces carry the IDs of the faces they came from.
   */
  readonly materialIds?: Uint32Array;
}

/** A face's material ID (1 when the mesh has none). */
export const materialId = (mesh: PolyMesh, face: number): number => mesh.materialIds?.[face] ?? 1;
/** The highest material ID a face may take. */
export const MAX_MATERIAL_ID = 65535;

export interface Bounds { readonly min: [number, number, number]; readonly max: [number, number, number] }

/** Incremental construction with vertex reuse by index. */
export class MeshBuilder {
  readonly #positions: number[] = [];
  readonly #starts: number[] = [0];
  readonly #vertices: number[] = [];
  readonly #smoothing: number[] = [];
  readonly #ids: number[] = [];

  vertex(x: number, y: number, z: number): number {
    this.#positions.push(x, y, z);
    return this.#positions.length / 3 - 1;
  }

  /** Adds a face; consecutive repeats (collapsed corners) are dropped, and fewer than 3 corners adds nothing. */
  face(corners: readonly number[], smoothing: number, id = 1): void {
    const unique = corners.filter((corner, index) => corner !== corners[(index + corners.length - 1) % corners.length]);
    if (unique.length < 3) return;
    this.#vertices.push(...unique);
    this.#starts.push(this.#vertices.length);
    this.#smoothing.push(smoothing >>> 0);
    this.#ids.push(id);
  }

  build(): PolyMesh {
    return {
      positions: new Float32Array(this.#positions), faceStarts: new Uint32Array(this.#starts),
      faceVertices: new Uint32Array(this.#vertices), smoothing: new Uint32Array(this.#smoothing),
      ...(this.#ids.some((id) => id !== 1) ? { materialIds: new Uint32Array(this.#ids) } : {}),
    };
  }
}

export const faceCount = (mesh: PolyMesh) => mesh.faceStarts.length - 1;
export const vertexCount = (mesh: PolyMesh) => mesh.positions.length / 3;

/** Unnormalised face normal by Newell's method: robust for any planar or slightly bent polygon. */
export function faceNormal(mesh: PolyMesh, face: number): [number, number, number] {
  const { positions: p, faceStarts, faceVertices } = mesh;
  let x = 0, y = 0, z = 0;
  const start = faceStarts[face]!, end = faceStarts[face + 1]!;
  for (let corner = start; corner < end; corner += 1) {
    const a = faceVertices[corner]! * 3, b = faceVertices[corner + 1 === end ? start : corner + 1]! * 3;
    x += (p[a + 1]! - p[b + 1]!) * (p[a + 2]! + p[b + 2]!);
    y += (p[a + 2]! - p[b + 2]!) * (p[a]! + p[b]!);
    z += (p[a]! - p[b]!) * (p[a + 1]! + p[b + 1]!);
  }
  return [x, y, z];
}

/**
 * Every face as triangles, as indices into the face-corner list (corner c is faceVertices[c]): a fan for convex
 * faces, ear clipping for the rest (filled outlines, holes joined by a bridge). Each face gives exactly its corner
 * count less two triangles, padded with empty ones where ear clipping needs fewer, so face f's triangles are
 * easy to find.
 */
export function triangulateCorners(mesh: PolyMesh): Uint32Array {
  const { faceStarts } = mesh;
  let total = 0;
  for (let face = 0; face < faceCount(mesh); face += 1) total += faceStarts[face + 1]! - faceStarts[face]! - 2;
  const triangles = new Uint32Array(total * 3);
  let at = 0;
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const start = faceStarts[face]!, end = faceStarts[face + 1]!;
    const flat = end - start > 3 ? concaveOutline(mesh, face) : undefined;
    if (!flat) {
      for (let corner = start + 1; corner < end - 1; corner += 1) {
        triangles[at++] = start; triangles[at++] = corner; triangles[at++] = corner + 1;
      }
      continue;
    }
    let made = 0;
    for (const [a, b, c] of ShapeUtils.triangulateShape(flat.points, [])) {
      if (made === end - start - 2) break;
      // Ear clipping may wind a triangle either way; each keeps the face's own winding.
      const [ax, ay] = [flat.points[a!]!.x, flat.points[a!]!.y], [bx, by] = [flat.points[b!]!.x, flat.points[b!]!.y], [cx, cy] = [flat.points[c!]!.x, flat.points[c!]!.y];
      const turn = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
      triangles[at++] = start + a!;
      triangles[at++] = start + (turn * flat.winding >= 0 ? b! : c!);
      triangles[at++] = start + (turn * flat.winding >= 0 ? c! : b!);
      made += 1;
    }
    for (; made < end - start - 2; made += 1) { triangles[at++] = start; triangles[at++] = start; triangles[at++] = start; }
  }
  return triangles;
}

/**
 * A face that a fan would draw wrongly, flattened onto the plane it mostly faces: one with a corner that turns
 * against its winding (a filled outline's hollow, or a hole joined by a bridge). Undefined for convex faces.
 */
function concaveOutline(mesh: PolyMesh, face: number): { points: Vector2[]; winding: number } | undefined {
  const { positions: p, faceStarts, faceVertices } = mesh;
  const start = faceStarts[face]!, end = faceStarts[face + 1]!, count = end - start;
  const normal = faceNormal(mesh, face);
  const [ax, ay, az] = normal.map(Math.abs) as [number, number, number];
  // Drop the axis the face looks along most; that axis's normal component is twice its area in the plane left.
  const [u, v, along] = az >= ax && az >= ay ? [0, 1, 2] : ax >= ay ? [1, 2, 0] : [2, 0, 1];
  const winding = normal[along]! >= 0 ? 1 : -1;
  const tolerance = 1e-12 * Math.abs(normal[along]!);
  const x = (corner: number) => p[faceVertices[start + (corner % count)]! * 3 + u]!;
  const y = (corner: number) => p[faceVertices[start + (corner % count)]! * 3 + v]!;
  let concave = false;
  for (let index = 0; !concave && index < count; index += 1) {
    const turn = (x(index + 1) - x(index)) * (y(index + 2) - y(index + 1)) - (y(index + 1) - y(index)) * (x(index + 2) - x(index + 1));
    concave = turn * winding < -tolerance;
  }
  if (!concave) return undefined;
  return { points: Array.from({ length: count }, (_, index) => new Vector2(x(index), y(index))), winding };
}

/** Each polygon edge once, as vertex index pairs (lower index first). */
export function uniqueEdges(mesh: PolyMesh): Uint32Array {
  const seen = new Set<number>();
  const edges: number[] = [];
  const count = vertexCount(mesh);
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    for (let corner = start; corner < end; corner += 1) {
      const a = mesh.faceVertices[corner]!, b = mesh.faceVertices[corner + 1 === end ? start : corner + 1]!;
      const low = Math.min(a, b), high = Math.max(a, b);
      const key = low * count + high;
      if (!seen.has(key)) { seen.add(key); edges.push(low, high); }
    }
  }
  return new Uint32Array(edges);
}

/**
 * One normal per face corner: the face normal for flat faces, otherwise the area-weighted average of
 * the faces around that vertex that share a smoothing bit with this face.
 */
export function cornerNormals(mesh: PolyMesh): Float32Array {
  const faces = faceCount(mesh);
  const normals = new Float32Array(faces * 3);
  for (let face = 0; face < faces; face += 1) normals.set(faceNormal(mesh, face), face * 3);
  // Vertex -> faces adjacency in compressed rows.
  const vertices = vertexCount(mesh);
  const counts = new Uint32Array(vertices + 1);
  for (const vertex of mesh.faceVertices) counts[vertex + 1]! += 1;
  for (let vertex = 0; vertex < vertices; vertex += 1) counts[vertex + 1]! += counts[vertex]!;
  const around = new Uint32Array(mesh.faceVertices.length);
  const fill = counts.slice(0, vertices);
  for (let face = 0; face < faces; face += 1) {
    for (let corner = mesh.faceStarts[face]!; corner < mesh.faceStarts[face + 1]!; corner += 1) around[fill[mesh.faceVertices[corner]!]!++] = face;
  }
  const result = new Float32Array(mesh.faceVertices.length * 3);
  for (let face = 0; face < faces; face += 1) {
    const groups = mesh.smoothing[face]!;
    for (let corner = mesh.faceStarts[face]!; corner < mesh.faceStarts[face + 1]!; corner += 1) {
      let x = normals[face * 3]!, y = normals[face * 3 + 1]!, z = normals[face * 3 + 2]!;
      if (groups !== 0) {
        x = 0; y = 0; z = 0;
        const vertex = mesh.faceVertices[corner]!;
        for (let index = counts[vertex]!; index < counts[vertex + 1]!; index += 1) {
          const other = around[index]!;
          if ((mesh.smoothing[other]! & groups) === 0) continue;
          x += normals[other * 3]!; y += normals[other * 3 + 1]!; z += normals[other * 3 + 2]!;
        }
      }
      const length = Math.hypot(x, y, z) || 1;
      result[corner * 3] = x / length; result[corner * 3 + 1] = y / length; result[corner * 3 + 2] = z / length;
    }
  }
  return result;
}

export function meshBounds(mesh: PolyMesh): Bounds {
  const min: [number, number, number] = [Infinity, Infinity, Infinity];
  const max: [number, number, number] = [-Infinity, -Infinity, -Infinity];
  for (let index = 0; index < mesh.positions.length; index += 3) {
    for (let axis = 0; axis < 3; axis += 1) {
      const value = mesh.positions[index + axis]!;
      if (value < min[axis]!) min[axis] = value;
      if (value > max[axis]!) max[axis] = value;
    }
  }
  return vertexCount(mesh) ? { min, max } : { min: [0, 0, 0], max: [0, 0, 0] };
}

/** Signed volume of a closed mesh; positive when every face is wound outwards. */
export function signedVolume(mesh: PolyMesh): number {
  const p = mesh.positions;
  const triangles = triangulateCorners(mesh);
  let volume = 0;
  for (let index = 0; index < triangles.length; index += 3) {
    const a = mesh.faceVertices[triangles[index]!]! * 3, b = mesh.faceVertices[triangles[index + 1]!]! * 3, c = mesh.faceVertices[triangles[index + 2]!]! * 3;
    volume += p[a]! * (p[b + 1]! * p[c + 2]! - p[b + 2]! * p[c + 1]!)
      - p[a + 1]! * (p[b]! * p[c + 2]! - p[b + 2]! * p[c]!)
      + p[a + 2]! * (p[b]! * p[c + 1]! - p[b + 1]! * p[c]!);
  }
  return volume / 6;
}

/** Mirror along Z and reverse every face, so a mirrored mesh stays wound outwards. */
export function mirrorZ(mesh: PolyMesh): PolyMesh {
  const positions = mesh.positions.slice();
  // `|| 0` keeps a mirrored zero a plain zero rather than -0.
  for (let index = 2; index < positions.length; index += 3) positions[index] = -positions[index]! || 0;
  const faceVertices = mesh.faceVertices.slice();
  for (let face = 0; face < faceCount(mesh); face += 1) faceVertices.subarray(mesh.faceStarts[face]!, mesh.faceStarts[face + 1]!).reverse();
  return { ...mesh, positions, faceVertices };
}

/** The mesh with `matrix` applied to its vertices; a mirroring matrix also reverses each face, so faces keep facing out. */
export function transformMesh(mesh: PolyMesh, matrix: Matrix4): PolyMesh {
  if (matrix.elements.every((value, index) => value === (index % 5 === 0 ? 1 : 0))) return mesh;
  const positions = new Float32Array(mesh.positions.length);
  const point = new Vector3();
  // Turns leave float noise such as 1e-16 where a coordinate is zero, and negative zeros.
  const clean = (value: number) => { const rounded = Math.round(value * 1e9) / 1e9; return rounded === 0 ? 0 : rounded; };
  for (let index = 0; index < positions.length; index += 3) {
    point.fromArray(mesh.positions, index).applyMatrix4(matrix);
    positions[index] = clean(point.x); positions[index + 1] = clean(point.y); positions[index + 2] = clean(point.z);
  }
  if (new Matrix3().setFromMatrix4(matrix).determinant() >= 0) return { ...mesh, positions };
  // A mirror turns each face round, so it still faces out; its corners' mapping coordinates turn with them.
  const faceVertices = new Uint32Array(mesh.faceVertices.length), uvs = mesh.uvs && new Float32Array(mesh.uvs.length);
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    for (let corner = start; corner < end; corner += 1) {
      const from = end - 1 - (corner - start);
      faceVertices[corner] = mesh.faceVertices[from]!;
      if (uvs) { uvs[corner * 2] = mesh.uvs![from * 2]!; uvs[corner * 2 + 1] = mesh.uvs![from * 2 + 1]!; }
    }
  }
  return { ...mesh, positions, faceVertices, ...(uvs ? { uvs } : {}) };
}

const topologies = new WeakMap<Uint32Array, { readonly starts: Uint32Array; readonly key: number }>();
/**
 * A 32-bit fingerprint of a mesh's faces (how many, and which vertices each goes round, in order), the same for the
 * same faces however the vertices move: what per-corner data such as Unwrap UVW's coordinates were made for.
 */
export function topologyKey(mesh: PolyMesh): number {
  const known = topologies.get(mesh.faceVertices);
  if (known?.starts === mesh.faceStarts) return known.key;
  let hash = 0x811c9dc5;
  const mix = (value: number) => { hash = Math.imul(hash ^ value, 0x01000193); };
  for (const start of mesh.faceStarts) mix(start);
  for (const vertex of mesh.faceVertices) mix(vertex);
  const key = hash >>> 0;
  topologies.set(mesh.faceVertices, { starts: mesh.faceStarts, key });
  return key;
}
