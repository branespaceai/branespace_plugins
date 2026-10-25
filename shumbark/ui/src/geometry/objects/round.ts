/** Sphere, GeoSphere, Cylinder, Cone, Tube and Torus. Spheres and the torus are centred; the others stand on their base. */
import { MeshBuilder, mirrorZ, type PolyMesh } from "../mesh/polymesh";
import { bool, num, type ParamValues } from "./params";

const TAU = Math.PI * 2;

/** A latitude-longitude sphere with poles on Z: `segments` around, half as many bands from pole to pole. */
export function buildSphere(params: ParamValues): PolyMesh {
  const r = Math.abs(num(params, "radius")), around = num(params, "segments"), group = bool(params, "smooth") ? 1 : 0;
  const bands = Math.max(2, Math.floor(around / 2));
  const builder = new MeshBuilder();
  const north = builder.vertex(0, 0, r);
  const rings: number[][] = [];
  for (let band = 1; band < bands; band += 1) {
    const theta = (Math.PI * band) / bands;
    rings.push(Array.from({ length: around }, (_, i) => {
      const phi = (TAU * i) / around;
      return builder.vertex(r * Math.sin(theta) * Math.cos(phi), r * Math.sin(theta) * Math.sin(phi), r * Math.cos(theta));
    }));
  }
  const south = builder.vertex(0, 0, -r);
  for (let i = 0; i < around; i += 1) {
    const next = (i + 1) % around;
    builder.face([north, rings[0]![i]!, rings[0]![next]!], group);
    for (let ring = 0; ring + 1 < rings.length; ring += 1) {
      builder.face([rings[ring]![i]!, rings[ring + 1]![i]!, rings[ring + 1]![next]!, rings[ring]![next]!], group);
    }
    builder.face([rings[rings.length - 1]![i]!, south, rings[rings.length - 1]![next]!], group);
  }
  return builder.build();
}

/** A geodesic sphere: an icosahedron with one vertex on +Z, each face split `segments` times along its edges. */
export function buildGeoSphere(params: ParamValues): PolyMesh {
  const r = Math.abs(num(params, "radius")), n = num(params, "segments"), group = bool(params, "smooth") ? 1 : 0;
  const t = (1 + Math.sqrt(5)) / 2;
  const tilt = Math.atan(1 / t);
  const base = [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]]
    .map(([x, y, z]) => [x!, y! * Math.cos(tilt) - z! * Math.sin(tilt), y! * Math.sin(tilt) + z! * Math.cos(tilt)] as const);
  const faces = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
    [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
  const builder = new MeshBuilder();
  const shared = new Map<string, number>();
  const point = (a: readonly number[], b: readonly number[], c: readonly number[], i: number, j: number) => {
    const x = a[0]! + ((b[0]! - a[0]!) * i) / n + ((c[0]! - a[0]!) * j) / n;
    const y = a[1]! + ((b[1]! - a[1]!) * i) / n + ((c[1]! - a[1]!) * j) / n;
    const z = a[2]! + ((b[2]! - a[2]!) * i) / n + ((c[2]! - a[2]!) * j) / n;
    const length = Math.hypot(x, y, z);
    const key = `${Math.round((x / length) * 1e7)},${Math.round((y / length) * 1e7)},${Math.round((z / length) * 1e7)}`;
    let vertex = shared.get(key);
    if (vertex === undefined) { vertex = builder.vertex((r * x) / length, (r * y) / length, (r * z) / length); shared.set(key, vertex); }
    return vertex;
  };
  for (const [ia, ib, ic] of faces) {
    const a = base[ia!]!, b = base[ib!]!, c = base[ic!]!;
    for (let i = 0; i < n; i += 1) {
      for (let j = 0; j < n - i; j += 1) {
        builder.face([point(a, b, c, i, j), point(a, b, c, i + 1, j), point(a, b, c, i, j + 1)], group);
        if (i + j < n - 1) builder.face([point(a, b, c, i + 1, j), point(a, b, c, i + 1, j + 1), point(a, b, c, i, j + 1)], group);
      }
    }
  }
  return builder.build();
}

interface Revolved { bottom: number; top: number; height: number; heightSegments: number; capSegments: number; sides: number; smooth: boolean }

/** A ring of vertices, or one shared vertex when the radius is zero (a cone's apex). */
function ring(builder: MeshBuilder, radius: number, z: number, sides: number): number[] {
  if (radius === 0) { const apex = builder.vertex(0, 0, z); return Array.from({ length: sides }, () => apex); }
  return Array.from({ length: sides }, (_, i) => builder.vertex(radius * Math.cos((TAU * i) / sides), radius * Math.sin((TAU * i) / sides), z));
}

/** Fills the disc inside `outer` with `segments` concentric bands; `up` makes it face +Z. */
function cap(builder: MeshBuilder, outer: number[], radius: number, z: number, segments: number, up: boolean, group: number): void {
  if (radius === 0) return;
  const sides = outer.length;
  if (segments <= 1) { builder.face(up ? outer : [...outer].reverse(), group); return; }
  let current = outer;
  for (let band = segments - 1; band >= 0; band -= 1) {
    const inner = band === 0 ? ring(builder, 0, z, sides) : ring(builder, (radius * band) / segments, z, sides);
    for (let i = 0; i < sides; i += 1) {
      const next = (i + 1) % sides;
      builder.face(up ? [current[i]!, current[next]!, inner[next]!, inner[i]!] : [current[i]!, inner[i]!, inner[next]!, current[next]!], group);
    }
    current = inner;
  }
}

function revolve(spec: Revolved): PolyMesh {
  const builder = new MeshBuilder();
  const h = Math.abs(spec.height);
  const levels = Array.from({ length: spec.heightSegments + 1 }, (_, k) => {
    const radius = spec.bottom + ((spec.top - spec.bottom) * k) / spec.heightSegments;
    return ring(builder, radius, (h * k) / spec.heightSegments, spec.sides);
  });
  for (let k = 0; k < spec.heightSegments; k += 1) {
    for (let i = 0; i < spec.sides; i += 1) {
      const next = (i + 1) % spec.sides;
      builder.face([levels[k]![i]!, levels[k]![next]!, levels[k + 1]![next]!, levels[k + 1]![i]!], spec.smooth ? 1 : 0);
    }
  }
  cap(builder, levels[spec.heightSegments]!, spec.top, h, spec.capSegments, true, 2);
  cap(builder, levels[0]!, spec.bottom, 0, spec.capSegments, false, 4);
  const mesh = builder.build();
  return spec.height < 0 ? mirrorZ(mesh) : mesh;
}

const revolvedParams = (params: ParamValues) => ({
  height: num(params, "height"), heightSegments: num(params, "height_segments"), capSegments: num(params, "cap_segments"),
  sides: num(params, "sides"), smooth: bool(params, "smooth"),
});

export function buildCylinder(params: ParamValues): PolyMesh {
  const radius = Math.abs(num(params, "radius"));
  return revolve({ ...revolvedParams(params), bottom: radius, top: radius });
}

/** Radius 1 at the base, radius 2 at the top; either may be zero for a pointed cone. */
export function buildCone(params: ParamValues): PolyMesh {
  return revolve({ ...revolvedParams(params), bottom: Math.abs(num(params, "radius1")), top: Math.abs(num(params, "radius2")) });
}

/** A hollow cylinder between radius 1 and radius 2 (either may be the outer one). */
export function buildTube(params: ParamValues): PolyMesh {
  const { height, heightSegments, capSegments, sides, smooth } = revolvedParams(params);
  const a = Math.abs(num(params, "radius1")), b = Math.abs(num(params, "radius2"));
  const outerRadius = Math.max(a, b), innerRadius = Math.min(a, b), h = Math.abs(height);
  const builder = new MeshBuilder();
  const z = (k: number) => (h * k) / heightSegments;
  const outer = Array.from({ length: heightSegments + 1 }, (_, k) => ring(builder, outerRadius, z(k), sides));
  const inner = Array.from({ length: heightSegments + 1 }, (_, k) => ring(builder, innerRadius, z(k), sides));
  for (let k = 0; k < heightSegments; k += 1) {
    for (let i = 0; i < sides; i += 1) {
      const next = (i + 1) % sides;
      builder.face([outer[k]![i]!, outer[k]![next]!, outer[k + 1]![next]!, outer[k + 1]![i]!], smooth ? 1 : 0);
      builder.face([inner[k]![i]!, inner[k + 1]![i]!, inner[k + 1]![next]!, inner[k]![next]!], smooth ? 2 : 0);
    }
  }
  for (const [level, up, group] of [[heightSegments, true, 4], [0, false, 8]] as const) {
    let current = outer[level]!;
    for (let band = capSegments - 1; band >= 0; band -= 1) {
      const next = band === 0 ? inner[level]! : ring(builder, innerRadius + ((outerRadius - innerRadius) * band) / capSegments, z(level), sides);
      for (let i = 0; i < sides; i += 1) {
        const j = (i + 1) % sides;
        builder.face(up ? [current[i]!, current[j]!, next[j]!, next[i]!] : [current[i]!, next[i]!, next[j]!, current[j]!], group);
      }
      current = next;
    }
  }
  const mesh = builder.build();
  return height < 0 ? mirrorZ(mesh) : mesh;
}

/** Radius 1 to the tube's centre line, radius 2 for the tube itself; lies flat on the XY plane. */
export function buildTorus(params: ParamValues): PolyMesh {
  const major = Math.abs(num(params, "radius1")), minor = Math.abs(num(params, "radius2"));
  const segments = num(params, "segments"), sides = num(params, "sides"), group = bool(params, "smooth") ? 1 : 0;
  const builder = new MeshBuilder();
  const grid = Array.from({ length: segments }, (_, i) => Array.from({ length: sides }, (_, j) => {
    const u = (TAU * i) / segments, v = (TAU * j) / sides;
    return builder.vertex((major + minor * Math.cos(v)) * Math.cos(u), (major + minor * Math.cos(v)) * Math.sin(u), minor * Math.sin(v));
  }));
  for (let i = 0; i < segments; i += 1) {
    for (let j = 0; j < sides; j += 1) {
      const ni = (i + 1) % segments, nj = (j + 1) % sides;
      builder.face([grid[i]![j]!, grid[ni]![j]!, grid[ni]![nj]!, grid[i]![nj]!], group);
    }
  }
  return builder.build();
}
