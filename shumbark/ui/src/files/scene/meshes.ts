/**
 * Editable meshes in MESH chunks: little-endian records of a key, the counts and the polygon mesh's arrays,
 * each 4-byte aligned so a reader maps the arrays without copying them. Small meshes share a chunk, so a
 * scene of many meshes stays a few chunks; a large mesh gets one of its own.
 */
import { COORDINATE_LIMIT } from "../../document/nodes";
import type { PolyMesh } from "../../geometry/mesh/polymesh";

export const MESH_CHUNK = "MESH";
/** Raw bytes a writer puts in one chunk before it starts another. */
export const MESH_CHUNK_TARGET = 16 * 1024 * 1024;
/** What a reader accepts per chunk and per mesh. */
export const MAX_MESH_CHUNK_BYTES = 1024 * 1024 * 1024;
export const MAX_MESH_VERTICES = 16_000_000;
export const MAX_MESH_CORNERS = 64_000_000;
const MAX_KEY_BYTES = 64;
const LITTLE_ENDIAN = new Uint8Array(new Uint16Array([1]).buffer)[0] === 1;

export class MeshDataError extends Error {}

const align = (value: number) => (value + 3) & ~3;
const keyBytes = (key: string) => new TextEncoder().encode(key);

export function meshRecordBytes(key: string, mesh: PolyMesh): number {
  return 4 + align(keyBytes(key).byteLength) + 16
    + mesh.positions.byteLength + mesh.faceStarts.byteLength + mesh.faceVertices.byteLength + mesh.smoothing.byteLength;
}

/** Groups of records that each fit one chunk, in order. */
export function groupMeshRecords(records: readonly (readonly [string, PolyMesh])[], target = MESH_CHUNK_TARGET): (readonly [string, PolyMesh])[][] {
  const groups: (readonly [string, PolyMesh])[][] = [];
  let size = 0;
  for (const record of records) {
    const bytes = meshRecordBytes(record[0], record[1]);
    if (groups.length === 0 || (size > 0 && size + bytes > target)) { groups.push([]); size = 0; }
    groups.at(-1)!.push(record);
    size += bytes;
  }
  return groups;
}

export function encodeMeshRecords(records: readonly (readonly [string, PolyMesh])[]): Uint8Array {
  const bytes = new Uint8Array(records.reduce((total, [key, mesh]) => total + meshRecordBytes(key, mesh), 0));
  const view = new DataView(bytes.buffer);
  let at = 0;
  const words = (array: Float32Array | Uint32Array) => {
    if (LITTLE_ENDIAN) bytes.set(new Uint8Array(array.buffer, array.byteOffset, array.byteLength), at);
    else array.forEach((value, index) => (array instanceof Float32Array ? view.setFloat32(at + index * 4, value, true) : view.setUint32(at + index * 4, value, true)));
    at += array.byteLength;
  };
  for (const [key, mesh] of records) {
    const name = keyBytes(key);
    view.setUint32(at, name.byteLength, true);
    bytes.set(name, at + 4);
    at += 4 + align(name.byteLength);
    view.setUint32(at, mesh.positions.length / 3, true);
    view.setUint32(at + 4, mesh.faceStarts.length - 1, true);
    view.setUint32(at + 8, mesh.faceVertices.length, true);
    at += 16;
    words(mesh.positions);
    words(mesh.faceStarts);
    words(mesh.faceVertices);
    words(mesh.smoothing);
  }
  return bytes;
}

/** Read every record of a chunk into `into`, refusing anything that is not a well-formed mesh. */
export function decodeMeshRecords(raw: Uint8Array, into: Map<string, PolyMesh>): void {
  // Typed arrays need 4-byte aligned offsets; a payload that is not aligned is copied once.
  const data = raw.byteOffset % 4 === 0 ? raw : raw.slice();
  const view = new DataView(data.buffer, data.byteOffset, data.byteLength);
  let at = 0;
  const need = (count: number) => { if (at + count > data.byteLength) throw new MeshDataError("Mesh data ends early."); };
  // Views into the payload where the platform is little-endian (all current ones); copies otherwise.
  const floats = (length: number): Float32Array => {
    need(length * 4);
    const start = at;
    const result = LITTLE_ENDIAN ? new Float32Array(data.buffer, data.byteOffset + start, length) : Float32Array.from({ length }, (_, index) => view.getFloat32(start + index * 4, true));
    at += length * 4;
    return result;
  };
  const integers = (length: number): Uint32Array => {
    need(length * 4);
    const start = at;
    const result = LITTLE_ENDIAN ? new Uint32Array(data.buffer, data.byteOffset + start, length) : Uint32Array.from({ length }, (_, index) => view.getUint32(start + index * 4, true));
    at += length * 4;
    return result;
  };
  while (at < data.byteLength) {
    need(4);
    const keyLength = view.getUint32(at, true);
    if (keyLength === 0 || keyLength > MAX_KEY_BYTES) throw new MeshDataError("A mesh record has an invalid key.");
    need(4 + align(keyLength));
    const key = new TextDecoder("utf-8", { fatal: true }).decode(data.subarray(at + 4, at + 4 + keyLength));
    at += 4 + align(keyLength);
    need(16);
    const vertices = view.getUint32(at, true), faces = view.getUint32(at + 4, true), corners = view.getUint32(at + 8, true);
    at += 16;
    if (vertices > MAX_MESH_VERTICES || corners > MAX_MESH_CORNERS || faces * 3 > corners) throw new MeshDataError(`The mesh ${key} is larger than this release can open.`);
    const mesh: PolyMesh = { positions: floats(vertices * 3), faceStarts: integers(faces + 1), faceVertices: integers(corners), smoothing: integers(faces) };
    checkMesh(mesh, key);
    if (into.has(key)) throw new MeshDataError("Two meshes in the file share a key.");
    into.set(key, mesh);
  }
}

/** Faces of at least three corners in order, indices in range and finite coordinates within the file's limits. */
export function checkMesh(mesh: PolyMesh, key: string): void {
  const vertices = mesh.positions.length / 3;
  const faces = mesh.faceStarts.length - 1;
  if (mesh.faceStarts[0] !== 0 || mesh.faceStarts[faces] !== mesh.faceVertices.length) throw new MeshDataError(`The faces of mesh ${key} are malformed.`);
  for (let face = 0; face < faces; face += 1) {
    if (mesh.faceStarts[face + 1]! - mesh.faceStarts[face]! < 3) throw new MeshDataError(`Mesh ${key} has a face with fewer than three corners.`);
  }
  for (const vertex of mesh.faceVertices) if (vertex >= vertices) throw new MeshDataError(`Mesh ${key} refers to a vertex it does not have.`);
  for (const value of mesh.positions) {
    if (!Number.isFinite(value) || Math.abs(value) > COORDINATE_LIMIT) throw new MeshDataError(`Mesh ${key} has a coordinate out of range.`);
  }
}
