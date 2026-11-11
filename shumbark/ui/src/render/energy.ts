/**
 * How much light rough GGX reflection keeps after one bounce off its facets, which the Path Tracer uses to give
 * back the rest (Turquin's compensation): the reflectance of a white mirror whose facets are
 * this rough, seen at this cosine, under the trace shader's own facets and Smith shadowing. Without it a rough
 * metal loses up to about half its light to the bounces between its facets. Worked out once, by sampling the
 * facets the view sees (Heitz's visible normals) on a fixed grid of random numbers, so it is the same every time.
 */
type Vec = readonly [number, number, number];

/** Cosines across and roughnesses down, from 0 to 1 at texel centres. */
export const SCATTER_SIZE = 32;
/** Visible-normal samples a cell takes, this many each way. */
const STRATA = 16;

let table: Float32Array | undefined;

/** The share kept at cosine `nv` and roughness `roughness` (the shader's, whose square is GGX's alpha). */
export function keptShare(nv: number, roughness: number): number {
  const alpha = Math.max(roughness * roughness, 1e-4), vz = Math.max(nv, 1e-3), vx = Math.sqrt(1 - vz * vz);
  const a2 = alpha * alpha, masking = Math.sqrt(a2 + (1 - a2) * vz * vz);
  const g1 = (2 * vz) / (vz + masking);
  let total = 0;
  for (let i = 0; i < STRATA; i += 1) {
    for (let j = 0; j < STRATA; j += 1) {
      const h = visibleNormal([vx, 0, vz], alpha, (i + 0.5) / STRATA, (j + 0.5) / STRATA);
      // The view mirrored about the facet; below the surface it is lost.
      const lz = 2 * (vx * h[0] + vz * h[2]) * h[2] - vz;
      if (lz <= 0) continue;
      // Shadowing and masking together over masking alone: the visible-normal estimate of the reflectance.
      total += (2 * lz * vz) / (lz * masking + vz * Math.sqrt(a2 + (1 - a2) * lz * lz)) / g1;
    }
  }
  return total / (STRATA * STRATA);
}

/** The table the trace shader reads, cosines across and roughnesses down. */
export function scatterTable(): Float32Array {
  if (table) return table;
  table = new Float32Array(SCATTER_SIZE * SCATTER_SIZE);
  for (let row = 0; row < SCATTER_SIZE; row += 1) {
    for (let column = 0; column < SCATTER_SIZE; column += 1) table[row * SCATTER_SIZE + column] = keptShare(column / (SCATTER_SIZE - 1), row / (SCATTER_SIZE - 1));
  }
  return table;
}

const cross = (a: Vec, b: Vec): Vec => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a: Vec): Vec => { const length = Math.hypot(...a); return [a[0] / length, a[1] / length, a[2] / length]; };

/** A facet normal the view `v` sees, chosen by two random numbers, as the trace shader's visibleNormal chooses it. */
function visibleNormal(v: Vec, alpha: number, u1: number, u2: number): Vec {
  const vh = unit([alpha * v[0], alpha * v[1], v[2]]);
  const lengthSquared = vh[0] * vh[0] + vh[1] * vh[1];
  const t1: Vec = lengthSquared > 0 ? [-vh[1] / Math.sqrt(lengthSquared), vh[0] / Math.sqrt(lengthSquared), 0] : [1, 0, 0], t2 = cross(vh, t1);
  const r = Math.sqrt(u1), phi = 2 * Math.PI * u2, p1 = r * Math.cos(phi), blend = 0.5 * (1 + vh[2]);
  const p2 = (1 - blend) * Math.sqrt(1 - p1 * p1) + blend * r * Math.sin(phi), up = Math.sqrt(Math.max(0, 1 - p1 * p1 - p2 * p2));
  const n = [0, 1, 2].map((axis) => p1 * t1[axis]! + p2 * t2[axis]! + up * vh[axis]!);
  return unit([alpha * n[0]!, alpha * n[1]!, Math.max(0, n[2]!)]);
}
