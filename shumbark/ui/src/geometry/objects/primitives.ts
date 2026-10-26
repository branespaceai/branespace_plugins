/** The ten standard primitives, in 3ds Max's Object Type order, with Max's parameter names and defaults. */
import { BOX_MAPPING, type Mapping } from "../mesh/mapping";
import type { PolyMesh } from "../mesh/polymesh";
import { buildBox, buildPlane, buildPyramid } from "./flat";
import { count, flag, length, type ParamSpec, type ParamValues } from "./params";
import { buildCone, buildCylinder, buildGeoSphere, buildSphere, buildTorus, buildTube } from "./round";
import { buildTeapot } from "./teapot";

export const PRIMITIVE_KINDS = ["box", "cone", "sphere", "geosphere", "cylinder", "tube", "torus", "pyramid", "teapot", "plane"] as const;
export type PrimitiveKind = (typeof PRIMITIVE_KINDS)[number];

export interface PrimitiveType {
  readonly label: string;
  /** Name prefix for new objects: Box001, Box002, ... */
  readonly prefix: string;
  readonly params: readonly ParamSpec[];
  readonly build: (params: ParamValues) => PolyMesh;
}

const smooth = flag("smooth", "Smooth", true);

export const PRIMITIVES: Readonly<Record<PrimitiveKind, PrimitiveType>> = {
  box: { label: "Box", prefix: "Box", build: buildBox, params: [
    length("length", "Length", 50), length("width", "Width", 50), length("height", "Height", 50, true),
    count("length_segments", "Length Segs", 1, 1, 100), count("width_segments", "Width Segs", 1, 1, 100), count("height_segments", "Height Segs", 1, 1, 100),
  ] },
  cone: { label: "Cone", prefix: "Cone", build: buildCone, params: [
    length("radius1", "Radius 1", 25), length("radius2", "Radius 2", 0), length("height", "Height", 50, true),
    count("height_segments", "Height Segments", 5, 1, 200), count("cap_segments", "Cap Segments", 1, 1, 100), count("sides", "Sides", 24, 3, 200), smooth,
  ] },
  sphere: { label: "Sphere", prefix: "Sphere", build: buildSphere, params: [
    length("radius", "Radius", 25), count("segments", "Segments", 32, 4, 200), smooth,
  ] },
  geosphere: { label: "GeoSphere", prefix: "GeoSphere", build: buildGeoSphere, params: [
    length("radius", "Radius", 25), count("segments", "Segments", 4, 1, 32), smooth,
  ] },
  cylinder: { label: "Cylinder", prefix: "Cylinder", build: buildCylinder, params: [
    length("radius", "Radius", 25), length("height", "Height", 50, true),
    count("height_segments", "Height Segments", 5, 1, 200), count("cap_segments", "Cap Segments", 1, 1, 100), count("sides", "Sides", 18, 3, 200), smooth,
  ] },
  tube: { label: "Tube", prefix: "Tube", build: buildTube, params: [
    length("radius1", "Radius 1", 25), length("radius2", "Radius 2", 15), length("height", "Height", 50, true),
    count("height_segments", "Height Segments", 5, 1, 200), count("cap_segments", "Cap Segments", 1, 1, 100), count("sides", "Sides", 18, 3, 200), smooth,
  ] },
  torus: { label: "Torus", prefix: "Torus", build: buildTorus, params: [
    length("radius1", "Radius 1", 25), length("radius2", "Radius 2", 10),
    count("segments", "Segments", 24, 3, 200), count("sides", "Sides", 12, 3, 200), smooth,
  ] },
  pyramid: { label: "Pyramid", prefix: "Pyramid", build: buildPyramid, params: [
    length("width", "Width", 50), length("depth", "Depth", 50), length("height", "Height", 50, true),
  ] },
  teapot: { label: "Teapot", prefix: "Teapot", build: buildTeapot, params: [
    length("radius", "Radius", 25), count("segments", "Segments", 4, 1, 32), smooth,
  ] },
  plane: { label: "Plane", prefix: "Plane", build: buildPlane, params: [
    length("length", "Length", 50), length("width", "Width", 50),
    count("length_segments", "Length Segs", 4, 1, 200), count("width_segments", "Width Segs", 4, 1, 200),
  ] },
};

export function isPrimitiveKind(value: unknown): value is PrimitiveKind {
  return typeof value === "string" && (PRIMITIVE_KINDS as readonly string[]).includes(value);
}

export function buildPrimitive(kind: PrimitiveKind, params: ParamValues): PolyMesh {
  return PRIMITIVES[kind].build(params);
}

/** Recently built meshes by parameters object, so display, picking and extents build each mesh once. */
const recent = new Map<ParamValues, { readonly kind: PrimitiveKind; readonly mesh: PolyMesh; readonly bytes: number }>();
const RECENT_BYTES = 64 * 1024 * 1024;
let recentBytes = 0;

/** The mesh for a kind and parameters; parameters are immutable, so the same object always gives the same mesh. */
/** How each kind maps a texture before any UVW Map: round shapes about their axis, planes flat, the rest as a box. */
export function naturalMapping(kind: PrimitiveKind): Mapping {
  switch (kind) {
    case "sphere": case "geosphere": return { type: "spherical", axis: 2, uTile: 1, vTile: 1 };
    case "cylinder": case "cone": case "tube": return { type: "cylindrical", axis: 2, uTile: 1, vTile: 1, caps: true };
    case "torus": return { type: "cylindrical", axis: 2, uTile: 1, vTile: 1 };
    case "plane": return { type: "planar", axis: 2, uTile: 1, vTile: 1 };
    default: return BOX_MAPPING;
  }
}

export function primitiveMesh(kind: PrimitiveKind, params: ParamValues): PolyMesh {
  const hit = recent.get(params);
  if (hit?.kind === kind) {
    recent.delete(params);
    recent.set(params, hit);
    return hit.mesh;
  }
  if (hit) { recent.delete(params); recentBytes -= hit.bytes; }
  const mesh = buildPrimitive(kind, params);
  const bytes = mesh.positions.byteLength + mesh.faceStarts.byteLength + mesh.faceVertices.byteLength + mesh.smoothing.byteLength;
  recent.set(params, { kind, mesh, bytes });
  recentBytes += bytes;
  // The newest mesh always stays, even when it alone is over the budget.
  for (const [key, entry] of recent) {
    if (recentBytes <= RECENT_BYTES || key === params) break;
    recent.delete(key);
    recentBytes -= entry.bytes;
  }
  return mesh;
}
