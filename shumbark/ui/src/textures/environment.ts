/**
 * What reflections see: the scene's sky, its background colour or, where a scene has no sky, a neutral studio
 * gradient for the viewports and sample slots. Each is a small cube texture whose colour depends only on how
 * far a direction points up (+Z), so it needs no rotation in a Z-up world, and three.js's mirrored X
 * for cube images changes nothing.
 */
import { CubeTexture, DataTexture, DataUtils, HalfFloatType, LinearFilter, RGBAFormat, SRGBColorSpace } from "three";
import type { Sky } from "../document/scene";

/**
 * A picture of everything round the scene, in linear light (r, g, b a pixel): equirectangular, its rows from the
 * zenith (+Z) down to the nadir and its columns round from -X through -Y, +X and +Y, so the middle looks along +X.
 */
export interface EnvironmentPicture { readonly width: number; readonly height: number; readonly data: Float32Array }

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

const peaks = new WeakMap<EnvironmentPicture, number>();
/**
 * What a picture's light, times `strength`, is divided by to keep within the 65504 that half floats hold: 1 for
 * most pictures, more for one with a sun far brighter than that, which renders multiply back.
 */
export function pictureScale(picture: EnvironmentPicture, strength: number): number {
  let peak = peaks.get(picture);
  if (peak === undefined) { peak = picture.data.reduce((high, value) => Math.max(high, value), 0); peaks.set(picture, peak); }
  return Math.max(1, (peak * strength) / 60000);
}

/** Where a direction falls on an environment picture turned `turn` radians about +Z: u round, v down from the zenith, each 0 to 1. */
export function pictureUv(x: number, y: number, z: number, turn = 0): [number, number] {
  const u = (Math.atan2(y, x) - turn) / (2 * Math.PI) + 0.5;
  return [u - Math.floor(u), Math.acos(Math.max(-1, Math.min(1, z / (Math.hypot(x, y, z) || 1)))) / Math.PI];
}

/** The picture's light in a direction, blended between its four nearest pixels, round the seam and clamped at the poles. */
export function pictureAt(picture: EnvironmentPicture, x: number, y: number, z: number, turn = 0): [number, number, number] {
  const { width, height, data } = picture;
  const [u, v] = pictureUv(x, y, z, turn);
  const fx = u * width - 0.5, fy = Math.min(height - 1, Math.max(0, v * height - 0.5));
  const x0 = Math.floor(fx), y0 = Math.floor(fy), tx = fx - x0, ty = fy - y0;
  const out: [number, number, number] = [0, 0, 0];
  for (const [dx, dy, weight] of [[0, 0, (1 - tx) * (1 - ty)], [1, 0, tx * (1 - ty)], [0, 1, (1 - tx) * ty], [1, 1, tx * ty]] as const) {
    const at = (Math.min(height - 1, y0 + dy) * width + (((x0 + dx) % width) + width) % width) * 3;
    for (let channel = 0; channel < 3; channel += 1) out[channel] += data[at + channel]! * weight;
  }
  return out;
}

/**
 * The picture as a cube of half floats, `size` texels a face, faces and directions as `skyCube` has them, each
 * pixel times `strength`. three.js reads cube images mirrored in X, so each texel holds the mirrored way's light.
 */
export function pictureCube(picture: EnvironmentPicture, size: number, turn: number, strength: number): CubeTexture {
  const faces = FACES.map((direction) => {
    const data = new Uint16Array(size * size * 4);
    for (let y = 0; y < size; y += 1) {
      for (let x = 0; x < size; x += 1) {
        const [dx, dy, dz] = direction((2 * (x + 0.5)) / size - 1, (2 * (y + 0.5)) / size - 1);
        const color = pictureAt(picture, -dx, dy, dz, turn);
        const at = (y * size + x) * 4;
        for (let channel = 0; channel < 3; channel += 1) data[at + channel] = DataUtils.toHalfFloat(Math.min(65000, color[channel]! * strength));
        data[at + 3] = DataUtils.toHalfFloat(1);
      }
    }
    return new DataTexture(data, size, size, RGBAFormat, HalfFloatType);
  });
  const cube = new CubeTexture(faces as unknown as HTMLImageElement[]);
  cube.type = HalfFloatType;
  cube.generateMipmaps = false;
  cube.minFilter = LinearFilter;
  cube.needsUpdate = true;
  return cube;
}

/**
 * Tables for choosing directions by how much light comes from them: a grid of at most 256 by 128 cells over the
 * picture, each weighed by its brightness and the solid angle it spans; `rows` sums the rows from the top, and
 * `columns` each row's cells from the left (width + 1 values a row), both from 0 to 1.
 */
export interface EnvironmentTables { readonly width: number; readonly height: number; readonly rows: Float32Array; readonly columns: Float32Array }
export function pictureTables(picture: EnvironmentPicture): EnvironmentTables {
  const width = Math.min(256, picture.width), height = Math.min(128, picture.height);
  const columns = new Float32Array(height * (width + 1)), rows = new Float32Array(height + 1);
  const brightness = cellBrightness(picture, width, height);
  for (let row = 0; row < height; row += 1) {
    const solid = Math.sin(((row + 0.5) / height) * Math.PI);
    let sum = 0;
    for (let column = 0; column < width; column += 1) {
      sum += brightness[row * width + column]! * solid + 1e-9;
      columns[row * (width + 1) + column + 1] = sum;
    }
    for (let column = 1; column <= width; column += 1) columns[row * (width + 1) + column]! /= sum;
    rows[row + 1] = rows[row]! + sum;
  }
  const total = rows[height]!;
  for (let row = 1; row <= height; row += 1) rows[row]! /= total;
  return { width, height, rows, columns };
}

/**
 * The mean brightness of the picture's pixels under each cell of a width by height grid over it, rows from the
 * top: a cell covers several pixels of a fine picture, and a sun a few pixels across must count for its light.
 */
function cellBrightness(picture: EnvironmentPicture, width: number, height: number): Float64Array {
  const { width: across, height: down, data } = picture;
  const sums = new Float64Array(width * height), counts = new Float64Array(width * height);
  for (let y = 0; y < down; y += 1) {
    const row = Math.min(height - 1, Math.floor((y * height) / down));
    for (let x = 0; x < across; x += 1) {
      const cell = row * width + Math.min(width - 1, Math.floor((x * width) / across)), at = (y * across + x) * 3;
      sums[cell]! += 0.2126 * data[at]! + 0.7152 * data[at + 1]! + 0.0722 * data[at + 2]!;
      counts[cell]! += 1;
    }
  }
  for (let cell = 0; cell < sums.length; cell += 1) sums[cell]! /= Math.max(1, counts[cell]!);
  return sums;
}
