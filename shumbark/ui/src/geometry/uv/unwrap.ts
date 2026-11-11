/**
 * Unwrap UVW: mapping coordinates edited by hand, kept per face corner. Flatten Mapping cuts the mesh into
 * charts of faces that face within Angle of the chart's first face and share an edge with it, projects each
 * chart flat along its mean normal, turns it to its smallest box, and packs the charts into the 0-1 square
 * with Spacing between them, largest first, in rows. Planar Map projects the chosen faces along their mean
 * normal into the box their coordinates had. Faces move, turn, mirror and scale about the middle of their box.
 */
import { Vector3 } from "three";
import { faceCount, faceNormal, topologyKey, type PolyMesh } from "../mesh/polymesh";
import type { ModifierResult } from "../modifiers/registry";

export const UNWRAP_CHANGED_NOTE = "The faces below changed since they were unwrapped; Reset UVWs or Flatten Mapping maps them afresh.";

/** Whether coordinates made for faces fingerprinted `topology` (when known) fit `mesh`: as many corners, and the same faces. */
export const fitsFaces = (mesh: PolyMesh, uvs: Float32Array, topology?: number): boolean =>
  uvs.length === mesh.faceVertices.length * 2 && (topology === undefined || topology === topologyKey(mesh));

/** What the Unwrap UVW modifier makes of `mesh`: its own coordinates where they still fit the faces, else the mesh's. */
export function unwrapResult(mesh: PolyMesh, uvs: Float32Array | undefined, topology?: number): ModifierResult {
  if (!uvs) return { mesh };
  if (!fitsFaces(mesh, uvs, topology)) return { mesh, note: UNWRAP_CHANGED_NOTE };
  return { mesh: { ...mesh, uvs } };
}

/** Coordinates as a file keeps them: base64 of little-endian 32-bit floats. */
export function uvsToText(uvs: Float32Array): string {
  const bytes = new Uint8Array(uvs.length * 4);
  const view = new DataView(bytes.buffer);
  uvs.forEach((value, index) => view.setFloat32(index * 4, value, true));
  let text = "";
  for (let at = 0; at < bytes.length; at += 0x8000) text += String.fromCharCode(...bytes.subarray(at, at + 0x8000));
  return btoa(text);
}

/**
 * A checksum of coordinates (FNV-1a of their bits), kept beside the faces' fingerprint in files: 0.0.21 writes
 * the fingerprint back unchanged after editing the coordinates itself, and the checksum then tells (see nodeJson).
 */
export function uvsChecksum(uvs: Float32Array): number {
  const bits = new Uint32Array(uvs.buffer, uvs.byteOffset, uvs.length);
  let hash = 0x811c9dc5;
  for (const word of bits) hash = Math.imul(hash ^ word, 0x01000193);
  return hash >>> 0;
}

/** How far from the origin mapping coordinates may lie in a scene file. */
export const UV_LIMIT = 1e6;

/** Coordinates from a file, or undefined unless they are pairs of finite numbers within a million of the origin. */
export function uvsFromText(value: unknown): Float32Array | undefined {
  if (typeof value !== "string" || !/^[A-Za-z0-9+/]*={0,2}$/.test(value)) return undefined;
  const bytes = Uint8Array.from(atob(value), (character) => character.charCodeAt(0));
  if (bytes.length % 8 !== 0) return undefined;
  const view = new DataView(bytes.buffer);
  const uvs = Float32Array.from({ length: bytes.length / 4 }, (_, index) => view.getFloat32(index * 4, true));
  return uvs.every((item) => Number.isFinite(item) && Math.abs(item) <= UV_LIMIT) ? uvs : undefined;
}

const corners = (mesh: PolyMesh, face: number) => ({ start: mesh.faceStarts[face]!, end: mesh.faceStarts[face + 1]! });

/** Two directions across `normal`, at right angles, for projecting onto the plane it faces. */
function basis(normal: Vector3): [Vector3, Vector3] {
  const up = Math.abs(normal.z) < 0.9 ? new Vector3(0, 0, 1) : new Vector3(0, 1, 0);
  const u = new Vector3().crossVectors(up, normal).normalize();
  return [u, new Vector3().crossVectors(normal, u).normalize()];
}

/** The faces' corners projected onto the plane across their mean normal, as (u, v) pairs per corner of `faces` in order. */
function project(mesh: PolyMesh, faces: readonly number[]): number[] {
  const normal = new Vector3();
  for (const face of faces) normal.add(new Vector3(...faceNormal(mesh, face)));
  if (normal.lengthSq() < 1e-18) normal.set(0, 0, 1);
  const [u, v] = basis(normal.normalize());
  const point = new Vector3(), out: number[] = [];
  for (const face of faces) {
    const { start, end } = corners(mesh, face);
    for (let corner = start; corner < end; corner += 1) {
      point.fromArray(mesh.positions, mesh.faceVertices[corner]! * 3);
      out.push(point.dot(u), point.dot(v));
    }
  }
  return out;
}

/** The (u, v) pairs turned by the angle that gives them the smallest box, tried in 5-degree steps. */
export function smallestBox(points: number[]): number[] {
  let best = points, area = Infinity;
  for (let step = 0; step < 18; step += 1) {
    const angle = (step * 5 * Math.PI) / 180, c = Math.cos(angle), s = Math.sin(angle);
    const turned = points.map((_, index) => (index % 2 === 0 ? c * points[index]! - s * points[index + 1]! : s * points[index - 1]! + c * points[index]!));
    const box = bounds(turned);
    const size = (box.maxU - box.minU) * (box.maxV - box.minV);
    if (size < area - 1e-12) { area = size; best = turned; }
  }
  return best;
}

export interface UvBox { readonly minU: number; readonly minV: number; readonly maxU: number; readonly maxV: number }
function bounds(points: ArrayLike<number>): UvBox {
  let minU = Infinity, minV = Infinity, maxU = -Infinity, maxV = -Infinity;
  for (let index = 0; index < points.length; index += 2) {
    minU = Math.min(minU, points[index]!); maxU = Math.max(maxU, points[index]!);
    minV = Math.min(minV, points[index + 1]!); maxV = Math.max(maxV, points[index + 1]!);
  }
  return minU <= maxU ? { minU, minV, maxU, maxV } : { minU: 0, minV: 0, maxU: 0, maxV: 0 };
}

/** Every corner of `faces`, face by face. */
export function faceCorners(mesh: PolyMesh, faces: Iterable<number>): number[] {
  const out: number[] = [];
  for (const face of faces) for (let corner = mesh.faceStarts[face]!; corner < mesh.faceStarts[face + 1]!; corner += 1) out.push(corner);
  return out;
}

/** The box round the coordinates of `corners`. */
export function cornersBox(uvs: Float32Array, corners: Iterable<number>): UvBox {
  const points: number[] = [];
  for (const corner of corners) points.push(uvs[corner * 2]!, uvs[corner * 2 + 1]!);
  return bounds(points);
}

/** The box round the coordinates of `faces` (all faces when none are given). */
export const facesBox = (mesh: PolyMesh, uvs: Float32Array, faces?: ReadonlySet<number>): UvBox =>
  cornersBox(uvs, faceCorners(mesh, faces ? [...faces].sort((a, b) => a - b) : Array.from({ length: faceCount(mesh) }, (_, face) => face)));

/** Charts of faces joined by edges and facing within `angle` degrees of each chart's first face. */
export function charts(mesh: PolyMesh, angle: number): number[][] {
  const faces = faceCount(mesh);
  const edges = new Map<string, number[]>();
  for (let face = 0; face < faces; face += 1) {
    const { start, end } = corners(mesh, face);
    for (let corner = start; corner < end; corner += 1) {
      const a = mesh.faceVertices[corner]!, b = mesh.faceVertices[corner + 1 < end ? corner + 1 : start]!;
      const key = a < b ? `${a},${b}` : `${b},${a}`;
      edges.set(key, [...(edges.get(key) ?? []), face]);
    }
  }
  const normals = Array.from({ length: faces }, (_, face) => new Vector3(...faceNormal(mesh, face)).normalize());
  const limit = Math.cos((angle * Math.PI) / 180);
  const chart = new Int32Array(faces).fill(-1);
  const out: number[][] = [];
  for (let seed = 0; seed < faces; seed += 1) {
    if (chart[seed] !== -1) continue;
    const members = [seed];
    chart[seed] = out.length;
    for (let at = 0; at < members.length; at += 1) {
      const face = members[at]!;
      const { start, end } = corners(mesh, face);
      for (let corner = start; corner < end; corner += 1) {
        const a = mesh.faceVertices[corner]!, b = mesh.faceVertices[corner + 1 < end ? corner + 1 : start]!;
        for (const other of edges.get(a < b ? `${a},${b}` : `${b},${a}`) ?? []) {
          if (chart[other] !== -1 || normals[other]!.dot(normals[seed]!) < limit) continue;
          chart[other] = out.length;
          members.push(other);
        }
      }
    }
    out.push(members);
  }
  return out;
}

/** Flatten Mapping: every face's coordinates from charts packed into the 0-1 square (see the module comment). */
export function flattenMapping(mesh: PolyMesh, angle = 66, spacing = 0.02): Float32Array {
  const uvs = new Float32Array(mesh.faceVertices.length * 2);
  const laid = charts(mesh, angle).map((faces) => {
    const points = smallestBox(project(mesh, faces));
    const box = bounds(points);
    return { faces, points, box, width: box.maxU - box.minU, height: box.maxV - box.minV };
  }).sort((a, b) => b.height - a.height || b.width - a.width);
  // Rows as wide as the square a little larger than the charts' total area, so the result is near square.
  const area = laid.reduce((total, chart) => total + (chart.width + spacing) * (chart.height + spacing), 0);
  const side = Math.max(Math.sqrt(area) * 1.05, ...laid.map((chart) => chart.width + spacing));
  const gap = spacing * Math.max(side, 1e-9);
  let x = 0, y = 0, row = 0, extent = 0;
  const places = laid.map((chart) => {
    if (x > 0 && x + chart.width > side) { x = 0; y += row + gap; row = 0; }
    const at = { u: x, v: y };
    x += chart.width + gap;
    row = Math.max(row, chart.height);
    extent = Math.max(extent, x, y + row);
    return at;
  });
  const scale = extent > 0 ? 1 / extent : 1;
  laid.forEach((chart, index) => {
    let at = 0;
    for (const face of chart.faces) {
      const { start, end } = corners(mesh, face);
      for (let corner = start; corner < end; corner += 1, at += 2) {
        uvs[corner * 2] = (chart.points[at]! - chart.box.minU + places[index]!.u) * scale;
        uvs[corner * 2 + 1] = (chart.points[at + 1]! - chart.box.minV + places[index]!.v) * scale;
      }
    }
  });
  return uvs;
}

/** Planar Map: the chosen faces projected along their mean normal, into the box their coordinates had (or 0-1). */
export function planarMap(mesh: PolyMesh, uvs: Float32Array, faces: ReadonlySet<number>): Float32Array {
  const chosen = [...faces].sort((a, b) => a - b);
  if (chosen.length === 0) return uvs;
  const points = project(mesh, chosen);
  const from = bounds(points), old = facesBox(mesh, uvs, faces);
  const target = old.maxU - old.minU > 1e-6 && old.maxV - old.minV > 1e-6 ? old : { minU: 0, minV: 0, maxU: 1, maxV: 1 };
  const scale = Math.min((target.maxU - target.minU) / Math.max(1e-12, from.maxU - from.minU), (target.maxV - target.minV) / Math.max(1e-12, from.maxV - from.minV));
  const out = uvs.slice();
  let at = 0;
  for (const face of chosen) {
    const { start, end } = corners(mesh, face);
    for (let corner = start; corner < end; corner += 1, at += 2) {
      out[corner * 2] = target.minU + (points[at]! - from.minU) * scale;
      out[corner * 2 + 1] = target.minV + (points[at + 1]! - from.minV) * scale;
    }
  }
  return out;
}

/** The coordinates of `corners` through the 2D affine [a, b, c, d, e, f] (u' = a u + c v + e, v' = b u + d v + f). */
export function transformCorners(uvs: Float32Array, corners: Iterable<number>, [a, b, c, d, e, f]: readonly number[]): Float32Array {
  const out = uvs.slice();
  for (const corner of new Set(corners)) {
    const u = uvs[corner * 2]!, v = uvs[corner * 2 + 1]!;
    out[corner * 2] = a! * u + c! * v + e!;
    out[corner * 2 + 1] = b! * u + d! * v + f!;
  }
  return out;
}

/** The coordinates of `faces` through the 2D affine [a, b, c, d, e, f]. */
export const transformFaces = (mesh: PolyMesh, uvs: Float32Array, faces: ReadonlySet<number>, affine: readonly number[]): Float32Array =>
  transformCorners(uvs, faceCorners(mesh, faces), affine);

/** An affine turning by `degrees`, mirroring or scaling about the middle of a box. */
export function aboutBox(box: UvBox, kind: "rotate" | "mirror_u" | "mirror_v" | "scale", amount = 0): number[] {
  const cu = (box.minU + box.maxU) / 2, cv = (box.minV + box.maxV) / 2;
  let a = 1, b = 0, c = 0, d = 1;
  if (kind === "rotate") { const angle = (amount * Math.PI) / 180; a = Math.cos(angle); b = Math.sin(angle); c = -b; d = a; }
  else if (kind === "mirror_u") a = -1;
  else if (kind === "mirror_v") d = -1;
  else a = d = amount;
  return [a, b, c, d, cu - a * cu - c * cv, cv - b * cu - d * cv];
}

/** The face whose coordinates hold (`u`, `v`), the last drawn first; undefined when none does. */
export function faceAt(mesh: PolyMesh, uvs: Float32Array, u: number, v: number): number | undefined {
  for (let face = faceCount(mesh) - 1; face >= 0; face -= 1) {
    const { start, end } = corners(mesh, face);
    let inside = false;
    for (let corner = start, last = end - 1; corner < end; last = corner, corner += 1) {
      const ui = uvs[corner * 2]!, vi = uvs[corner * 2 + 1]!, uj = uvs[last * 2]!, vj = uvs[last * 2 + 1]!;
      if ((vi > v) !== (vj > v) && u < ((uj - ui) * (v - vi)) / (vj - vi) + ui) inside = !inside;
    }
    if (inside) return face;
  }
  return undefined;
}

/** The faces whose middle lies in a box of coordinates. */
export function facesIn(mesh: PolyMesh, uvs: Float32Array, box: UvBox): number[] {
  const out: number[] = [];
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const { start, end } = corners(mesh, face);
    let u = 0, v = 0;
    for (let corner = start; corner < end; corner += 1) { u += uvs[corner * 2]!; v += uvs[corner * 2 + 1]!; }
    u /= end - start; v /= end - start;
    if (u >= box.minU && u <= box.maxU && v >= box.minV && v <= box.maxV) out.push(face);
  }
  return out;
}
