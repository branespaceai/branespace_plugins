/** Repeatable smooth noise: improved Perlin gradient noise over a seeded permutation, summed in octaves. */

/** A small seeded random generator (mulberry32), so a seed always gives the same field. */
function random(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const fade = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);
const mix = (t: number, a: number, b: number) => a + t * (b - a);
function gradient(hash: number, x: number, y: number, z: number): number {
  const h = hash & 15;
  const u = h < 8 ? x : y;
  const v = h < 4 ? y : h === 12 || h === 14 ? x : z;
  return ((h & 1) === 0 ? u : -u) + ((h & 2) === 0 ? v : -v);
}

/** Gradient noise in roughly -1..1, zero at whole-number points. */
export function gradientNoise(seed: number): (x: number, y: number, z: number) => number {
  const order = Array.from({ length: 256 }, (_, index) => index);
  const next = random(seed);
  for (let index = 255; index > 0; index -= 1) {
    const other = Math.floor(next() * (index + 1));
    [order[index], order[other]] = [order[other]!, order[index]!];
  }
  const p = new Uint8Array(512);
  for (let index = 0; index < 512; index += 1) p[index] = order[index & 255]!;
  return (x, y, z) => {
    const fx = Math.floor(x), fy = Math.floor(y), fz = Math.floor(z);
    const X = fx & 255, Y = fy & 255, Z = fz & 255;
    x -= fx; y -= fy; z -= fz;
    const u = fade(x), v = fade(y), w = fade(z);
    const A = p[X]! + Y, AA = p[A]! + Z, AB = p[A + 1]! + Z;
    const B = p[X + 1]! + Y, BA = p[B]! + Z, BB = p[B + 1]! + Z;
    return mix(w,
      mix(v, mix(u, gradient(p[AA]!, x, y, z), gradient(p[BA]!, x - 1, y, z)), mix(u, gradient(p[AB]!, x, y - 1, z), gradient(p[BB]!, x - 1, y - 1, z))),
      mix(v, mix(u, gradient(p[AA + 1]!, x, y, z - 1), gradient(p[BA + 1]!, x - 1, y, z - 1)), mix(u, gradient(p[AB + 1]!, x, y - 1, z - 1), gradient(p[BB + 1]!, x - 1, y - 1, z - 1))));
  };
}

/** Octaves of noise, each twice as fine and `roughness` times as strong as the last, scaled back to about -1..1. */
export function fractalNoise(seed: number, octaves: number, roughness: number): (x: number, y: number, z: number) => number {
  const base = gradientNoise(seed);
  const weights = Array.from({ length: octaves }, (_, octave) => (octave === 0 ? 1 : Math.max(0, roughness) ** octave));
  const total = weights.reduce((sum, weight) => sum + weight, 0);
  return (x, y, z) => {
    let value = 0;
    for (let octave = 0; octave < octaves; octave += 1) {
      const frequency = 2 ** octave;
      value += weights[octave]! * base(x * frequency, y * frequency, z * frequency);
    }
    return value / total;
  };
}
