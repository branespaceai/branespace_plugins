/**
 * Mapping coordinates, as the classic UVW Map gives them: per face corner, from a planar, cylindrical,
 * spherical or box projection of the object's own positions, fitted to the mesh's extent and tiled.
 * Cylindrical and spherical maps keep each face on one side of their seam; cylinders can map the faces that
 * look along their axis flat, as caps. Box maps project each face along its main direction, the right way
 * round when seen from outside.
 */
import { faceCount, faceNormal, meshBounds, type PolyMesh } from "./polymesh";

export type MappingType = "planar" | "cylindrical" | "spherical" | "box";
export type MappingAxis = 0 | 1 | 2;

export interface Mapping {
  readonly type: MappingType;
  /** The axis the projection runs along: planar maps look along it, cylinders and spheres turn about it. */
  readonly axis: MappingAxis;
  readonly uTile: number;
  readonly vTile: number;
  /** Cylindrical maps: faces that look along the axis are mapped flat. */
  readonly caps?: boolean;
}

export const BOX_MAPPING: Mapping = { type: "box", axis: 2, uTile: 1, vTile: 1 };

/** For an axis, the two across it in right-handed order: across Z, u runs along X and v along Y. */
const ACROSS: Readonly<Record<MappingAxis, readonly [MappingAxis, MappingAxis]>> = { 0: [1, 2], 1: [2, 0], 2: [0, 1] };
/** Box faces seen from outside: which axis u follows (and whether reversed), per main direction and sign. */
const BOX_U: Readonly<Record<string, readonly [MappingAxis, boolean, MappingAxis]>> = {
  "0+": [1, false, 2], "0-": [1, true, 2], "1+": [0, true, 2], "1-": [0, false, 2], "2+": [0, false, 1], "2-": [0, true, 1],
};

export function mapMesh(mesh: PolyMesh, mapping: Mapping): PolyMesh {
  return { ...mesh, uvs: cornerUVs(mesh, mapping) };
}

export function cornerUVs(mesh: PolyMesh, mapping: Mapping): Float32Array {
  const { min, max } = meshBounds(mesh);
  const size = [0, 1, 2].map((axis) => Math.max(1e-9, max[axis]! - min[axis]!));
  const center = [0, 1, 2].map((axis) => (min[axis]! + max[axis]!) / 2);
  const p = mesh.positions;
  const out = new Float32Array(mesh.faceVertices.length * 2);
  const along = mapping.axis;
  const [ua, va] = ACROSS[along];
  const flat = (axis: number, value: number, reverse = false) => (reverse ? max[axis]! - value : value - min[axis]!) / size[axis]!;
  for (let face = 0; face < faceCount(mesh); face += 1) {
    const start = mesh.faceStarts[face]!, end = mesh.faceStarts[face + 1]!;
    let type = mapping.type;
    let planar: readonly [MappingAxis, boolean, MappingAxis] = [ua, false, va];
    if (type === "box" || (type === "cylindrical" && mapping.caps)) {
      const normal = faceNormal(mesh, face);
      const main = ([0, 1, 2] as const).reduce((best, axis) => (Math.abs(normal[axis]) > Math.abs(normal[best]) ? axis : best), 0 as MappingAxis);
      if (type === "box") {
        planar = BOX_U[`${main}${normal[main] < 0 ? "-" : "+"}`]!;
        type = "planar";
      } else if (main === along && Math.abs(normal[along]) > 0.7 * Math.hypot(...normal)) {
        type = "planar";
      }
    }
    for (let corner = start; corner < end; corner += 1) {
      const at = mesh.faceVertices[corner]! * 3;
      let u: number, v: number;
      if (type === "planar") {
        u = flat(planar[0], p[at + planar[0]]!, planar[1]);
        v = flat(planar[2], p[at + planar[2]]!);
      } else {
        const x = p[at + ua]! - center[ua]!, y = p[at + va]! - center[va]!;
        u = x === 0 && y === 0 ? Number.NaN : Math.atan2(y, x) / (2 * Math.PI) + 0.5;
        if (type === "cylindrical") v = flat(along, p[at + along]!);
        else {
          const z = p[at + along]! - center[along]!;
          v = 0.5 + Math.asin(Math.max(-1, Math.min(1, z / (Math.hypot(x, y, z) || 1)))) / Math.PI;
        }
      }
      out[corner * 2] = u;
      out[corner * 2 + 1] = v;
    }
    if (type !== "planar") unwrap(out, start, end);
  }
  for (let index = 0; index < out.length; index += 2) {
    out[index] = out[index]! * mapping.uTile;
    out[index + 1] = out[index + 1]! * mapping.vTile;
  }
  return out;
}

/** Keeps a face on one side of the seam, and gives corners on the axis the face's other corners' mean. */
function unwrap(out: Float32Array, start: number, end: number): void {
  let low = Infinity, high = -Infinity;
  for (let corner = start; corner < end; corner += 1) {
    const u = out[corner * 2]!;
    if (Number.isNaN(u)) continue;
    low = Math.min(low, u);
    high = Math.max(high, u);
  }
  if (!Number.isFinite(low)) {
    for (let corner = start; corner < end; corner += 1) out[corner * 2] = 0.5;
    return;
  }
  let sum = 0, count = 0;
  for (let corner = start; corner < end; corner += 1) {
    const u = out[corner * 2]!;
    if (Number.isNaN(u)) continue;
    const fixed = high - low > 0.5 && u < 0.5 ? u + 1 : u;
    out[corner * 2] = fixed;
    sum += fixed;
    count += 1;
  }
  for (let corner = start; corner < end; corner += 1) if (Number.isNaN(out[corner * 2]!)) out[corner * 2] = sum / count;
}
