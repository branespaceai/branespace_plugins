/** Box, Plane and Pyramid: flat-sided primitives with their pivot at the base centre (Box, Pyramid) or centre (Plane). */
import { MeshBuilder, mirrorZ, type PolyMesh } from "../mesh/polymesh";
import { num, type ParamValues } from "./params";

/** Width runs along X, length along Y and height along Z, as in 3ds Max; a negative height grows downwards. */
export function buildBox(params: ParamValues): PolyMesh {
  const w = Math.abs(num(params, "width")), l = Math.abs(num(params, "length")), h = num(params, "height");
  const W = num(params, "width_segments"), L = num(params, "length_segments"), H = num(params, "height_segments");
  const builder = new MeshBuilder();
  const lattice = new Map<number, number>();
  const at = (i: number, j: number, k: number) => {
    const key = i + (W + 1) * (j + (L + 1) * k);
    let vertex = lattice.get(key);
    if (vertex === undefined) {
      vertex = builder.vertex(-w / 2 + (w * i) / W, -l / 2 + (l * j) / L, (Math.abs(h) * k) / H);
      lattice.set(key, vertex);
    }
    return vertex;
  };
  for (let i = 0; i < W; i += 1) {
    for (let j = 0; j < L; j += 1) {
      builder.face([at(i, j, 0), at(i, j + 1, 0), at(i + 1, j + 1, 0), at(i + 1, j, 0)], 1, 1);
      builder.face([at(i, j, H), at(i + 1, j, H), at(i + 1, j + 1, H), at(i, j + 1, H)], 2, 2);
    }
    for (let k = 0; k < H; k += 1) {
      builder.face([at(i, 0, k), at(i + 1, 0, k), at(i + 1, 0, k + 1), at(i, 0, k + 1)], 4, 3);
      builder.face([at(i, L, k), at(i, L, k + 1), at(i + 1, L, k + 1), at(i + 1, L, k)], 8, 5);
    }
  }
  for (let j = 0; j < L; j += 1) {
    for (let k = 0; k < H; k += 1) {
      builder.face([at(0, j, k), at(0, j, k + 1), at(0, j + 1, k + 1), at(0, j + 1, k)], 16, 6);
      builder.face([at(W, j, k), at(W, j + 1, k), at(W, j + 1, k + 1), at(W, j, k + 1)], 32, 4);
    }
  }
  const mesh = builder.build();
  return h < 0 ? mirrorZ(mesh) : mesh;
}

/** A one-sided grid in the XY plane facing +Z, centred on the pivot. */
export function buildPlane(params: ParamValues): PolyMesh {
  const w = Math.abs(num(params, "width")), l = Math.abs(num(params, "length"));
  const W = num(params, "width_segments"), L = num(params, "length_segments");
  const builder = new MeshBuilder();
  const row = (j: number) => Array.from({ length: W + 1 }, (_, i) => builder.vertex(-w / 2 + (w * i) / W, -l / 2 + (l * j) / L, 0));
  const rows = Array.from({ length: L + 1 }, (_, j) => row(j));
  for (let j = 0; j < L; j += 1) {
    for (let i = 0; i < W; i += 1) builder.face([rows[j]![i]!, rows[j]![i + 1]!, rows[j + 1]![i + 1]!, rows[j + 1]![i]!], 1);
  }
  return builder.build();
}

/** Width along X, depth along Y, apex on the Z axis. */
export function buildPyramid(params: ParamValues): PolyMesh {
  const w = Math.abs(num(params, "width")), d = Math.abs(num(params, "depth")), h = num(params, "height");
  const builder = new MeshBuilder();
  const corners = [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([x, y]) => builder.vertex(x!, y!, 0));
  const apex = builder.vertex(0, 0, Math.abs(h));
  const [p0, p1, p2, p3] = corners as [number, number, number, number];
  builder.face([p0, p3, p2, p1], 1);
  builder.face([p0, p1, apex], 2);
  builder.face([p1, p2, apex], 4);
  builder.face([p2, p3, apex], 8);
  builder.face([p3, p0, apex], 16);
  const mesh = builder.build();
  return h < 0 ? mirrorZ(mesh) : mesh;
}
