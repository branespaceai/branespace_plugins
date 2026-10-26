/**
 * What reflections see: the scene's sky, its background colour or, where a scene has no sky, a neutral studio
 * gradient for the viewports and sample slots. Each is a small cube texture whose colour depends only on how
 * far a direction points up (+Z), so it needs no rotation in a Z-up world, and three.js's mirrored X
 * for cube images changes nothing.
 */
import { CubeTexture, DataTexture, LinearFilter, SRGBColorSpace } from "three";
import type { Sky } from "../document/scene";

/** A sky's colours, which are all a cube texture of it needs. */
export type SkyColors = Pick<Sky, "zenith" | "horizon" | "ground">;

/** The gradient viewports reflect when the scene has no sky. */
export const STUDIO_SKY: SkyColors = { zenith: 0xbcc1c8, horizon: 0x8e9298, ground: 0x3e3e40 };

type Rgb = [number, number, number];
const channels = (value: number): Rgb => [(value >> 16) & 255, (value >> 8) & 255, value & 255];
const mix = (a: Rgb, b: Rgb, t: number): Rgb => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];

/** The sky's colour, as 0-255 channels, in a direction whose up component is `z`, from -1 to 1. */
export function skyColor(sky: SkyColors, z: number): Rgb {
  if (z >= 0) return mix(channels(sky.horizon), channels(sky.zenith), Math.sqrt(z));
  // The ground meets the horizon in a narrow band, as a real horizon looks from a little above it.
  return mix(channels(sky.horizon), channels(sky.ground), Math.min(1, -z * 6));
}

/** The direction of texel (s, t), each from -1 to 1, on each cube face in WebGL's order: +X, -X, +Y, -Y, +Z, -Z. */
const FACES: readonly ((s: number, t: number) => readonly [number, number, number])[] = [
  (s, t) => [1, -t, -s], (s, t) => [-1, -t, s], (s, t) => [s, 1, t], (s, t) => [s, -1, -t], (s, t) => [s, -t, 1], (s, t) => [-s, -t, -1],
];

/** The sky as a cube texture of `size` texels a face (16 at least, which prefiltering for rough surfaces needs). */
export function skyCube(sky: SkyColors, size = 32): CubeTexture {
  const faces = FACES.map((direction) => {
    const data = new Uint8Array(size * size * 4);
    for (let y = 0; y < size; y += 1) {
      for (let x = 0; x < size; x += 1) {
        const [dx, dy, dz] = direction((2 * (x + 0.5)) / size - 1, (2 * (y + 0.5)) / size - 1);
        const color = skyColor(sky, dz / Math.hypot(dx, dy, dz));
        const at = (y * size + x) * 4;
        data[at] = Math.round(color[0]); data[at + 1] = Math.round(color[1]); data[at + 2] = Math.round(color[2]); data[at + 3] = 255;
      }
    }
    return new DataTexture(data, size, size);
  });
  const cube = new CubeTexture(faces as unknown as HTMLImageElement[]);
  cube.colorSpace = SRGBColorSpace;
  cube.generateMipmaps = false;
  cube.minFilter = LinearFilter;
  cube.needsUpdate = true;
  return cube;
}

/** A cube of one colour, for scenes that show a background colour. */
export const colorCube = (color: number): CubeTexture => skyCube({ zenith: color, horizon: color, ground: color }, 16);
