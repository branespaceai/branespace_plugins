/**
 * How far a mapping stretches each face. Where a texture's squares stay square on a face, as large as the mapping
 * draws them on the mesh as a whole, the stretch is 1; drawn out (or squeezed) one way by half again it is 1.5,
 * twice over 2. A face whose coordinates turn over, or collapse onto a line, has no finite stretch.
 */
import { faceCount, triangulateCorners, type PolyMesh } from "../mesh/polymesh";

/** Each face's stretch: its triangles', weighted by their area on the model; Infinity where one turns over. */
export function faceStretch(mesh: PolyMesh, uvs: Float32Array): Float32Array {
  const corners = triangulateCorners(mesh);
  const count = faceCount(mesh);
  // Each triangle's face, area on the model and the two scales its mapping draws it at (the most and the least).
  const faces: number[] = [], areas: number[] = [], most: number[] = [], least: number[] = [];
  let modelArea = 0, mappedArea = 0;
  for (let face = 0; face < count; face += 1) {
    for (let at = (mesh.faceStarts[face]! - 2 * face) * 3; at < (mesh.faceStarts[face + 1]! - 2 * (face + 1)) * 3; at += 3) {
      const [a, b, c] = [corners[at]!, corners[at + 1]!, corners[at + 2]!];
      const p = [a, b, c].map((corner) => mesh.faceVertices[corner]! * 3);
      const e = [0, 1, 2].map((axis) => mesh.positions[p[1]! + axis]! - mesh.positions[p[0]! + axis]!);
      const f = [0, 1, 2].map((axis) => mesh.positions[p[2]! + axis]! - mesh.positions[p[0]! + axis]!);
      const twice = Math.hypot(e[1]! * f[2]! - e[2]! * f[1]!, e[2]! * f[0]! - e[0]! * f[2]!, e[0]! * f[1]! - e[1]! * f[0]!);
      const length = Math.hypot(e[0]!, e[1]!, e[2]!);
      if (length < 1e-12 || twice < 1e-12 * Math.max(1, length * length)) continue;
      // The triangle in its own plane, its first edge along x; the mapping's derivative from there to (u, v).
      const x1 = length, x2 = (f[0]! * e[0]! + f[1]! * e[1]! + f[2]! * e[2]!) / length, y2 = twice / length;
      const du1 = uvs[b * 2]! - uvs[a * 2]!, dv1 = uvs[b * 2 + 1]! - uvs[a * 2 + 1]!;
      const du2 = uvs[c * 2]! - uvs[a * 2]!, dv2 = uvs[c * 2 + 1]! - uvs[a * 2 + 1]!;
      const j11 = du1 / x1, j12 = (du2 - (du1 * x2) / x1) / y2, j21 = dv1 / x1, j22 = (dv2 - (dv1 * x2) / x1) / y2;
      const determinant = j11 * j22 - j12 * j21;
      const half = (j11 * j11 + j12 * j12 + j21 * j21 + j22 * j22) / 2, root = Math.sqrt(Math.max(0, half * half - determinant * determinant));
      faces.push(face);
      areas.push(twice / 2);
      // A triangle turned over (or flat) in (u, v) counts as having no smaller scale.
      most.push(Math.sqrt(half + root));
      least.push(determinant > 0 ? Math.sqrt(Math.max(0, half - root)) : 0);
      modelArea += twice / 2;
      mappedArea += (Math.abs(determinant) * twice) / 2;
    }
  }
  const scale = modelArea > 0 ? Math.sqrt(mappedArea / modelArea) : 0;
  const weighted = new Float64Array(count), weights = new Float64Array(count);
  faces.forEach((face, at) => {
    const stretch = scale > 0 && least[at]! > 0 ? Math.max(most[at]! / scale, scale / least[at]!) : Infinity;
    weighted[face] += areas[at]! * stretch;
    weights[face] += areas[at]!;
  });
  // A face with no area on the model has nothing to stretch.
  return Float32Array.from(weighted, (total, face) => (weights[face]! > 0 ? total / weights[face]! : 1));
}

/** Blue where a face is even, through green and yellow, to red where it stretches twice over or more. */
export function stretchColor(stretch: number, alpha = 1): string {
  const t = Number.isFinite(stretch) ? Math.min(1, Math.max(0, Math.log2(stretch))) : 1;
  return `hsla(${Math.round(240 * (1 - t))}, 85%, 50%, ${alpha})`;
}
