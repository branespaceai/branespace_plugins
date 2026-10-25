/** The Utah teapot from three's Bezier patches, rebuilt as welded quads, Z-up and standing on its base. */
import { TeapotGeometry } from "three/examples/jsm/geometries/TeapotGeometry.js";
import { MeshBuilder, type PolyMesh } from "../mesh/polymesh";
import { bool, num, type ParamValues } from "./params";

export function buildTeapot(params: ParamValues): PolyMesh {
  const radius = Math.abs(num(params, "radius")), segments = num(params, "segments"), group = bool(params, "smooth") ? 1 : 0;
  const builder = new MeshBuilder();
  if (radius === 0) return builder.build();
  const geometry = new TeapotGeometry(radius, segments, true, true, true, true, true);
  const position = geometry.getAttribute("position");
  const perRow = segments + 1, perPatch = perRow * perRow, patches = position.count / perPatch;
  // Patches repeat their border vertices; weld them so normals smooth across patch seams.
  const welded = new Uint32Array(position.count);
  const shared = new Map<string, number>();
  const unit = 1e5 / radius;
  let lowest = Infinity;
  for (let index = 0; index < position.count; index += 1) {
    const x = position.getX(index), y = -position.getZ(index), z = position.getY(index);
    lowest = Math.min(lowest, z);
    const key = `${Math.round(x * unit)},${Math.round(y * unit)},${Math.round(z * unit)}`;
    let vertex = shared.get(key);
    if (vertex === undefined) { vertex = builder.vertex(x, y, z); shared.set(key, vertex); }
    welded[index] = vertex;
  }
  for (let patch = 0; patch < patches; patch += 1) {
    for (let s = 0; s < segments; s += 1) {
      for (let t = 0; t < segments; t += 1) {
        const v1 = patch * perPatch + s * perRow + t, v2 = v1 + 1, v3 = v2 + perRow, v4 = v1 + perRow;
        builder.face([welded[v1]!, welded[v2]!, welded[v3]!, welded[v4]!], group);
      }
    }
  }
  geometry.dispose();
  const mesh = builder.build();
  for (let index = 2; index < mesh.positions.length; index += 3) mesh.positions[index] = mesh.positions[index]! - lowest;
  return mesh;
}
