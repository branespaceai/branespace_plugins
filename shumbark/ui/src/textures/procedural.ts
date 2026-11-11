/**
 * Procedural maps baked into square RGBA pixels: one tile of the map, which a texture repeats by the map's U
 * and V tiling. The noise is periodic value noise, so noise, marble and wood tile seamlessly like checkers and
 * bricks; nothing is random beyond the seed, so a map always bakes the same pixels. Row 0 is v = 0, as
 * three.js data textures read it.
 */
import { hex, num, text, type ParamValues } from "../geometry/objects/params";
import type { MaterialMap, MonoChannel } from "./maps";

export const BAKE_SIZE = 512;

export type Rgb = readonly [number, number, number];
/** What a map shows at a point of its tile, u and v from 0 to 1, as 0-255 channels. */
export type Pattern = (u: number, v: number) => Rgb;

const rgb = (value: number): Rgb => [(value >> 16) & 255, (value >> 8) & 255, value & 255];
const mix = (a: Rgb, b: Rgb, t: number): Rgb => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const fract = (value: number) => value - Math.floor(value);
const smooth = (t: number) => t * t * t * (t * (t * 6 - 15) + 10);
const color = (params: ParamValues, key: string) => rgb(hex(params, key));

/** A hash of a lattice point and a seed, from 0 to 1. */
function hash(i: number, j: number, seed: number): number {
  let h = Math.imul(i, 374761393) ^ Math.imul(j, 668265263) ^ Math.imul(seed + 1, 2147483647);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

/** Value noise that repeats every `period` lattice cells in u and v, so a tile meets its neighbours. */
export function periodicNoise(u: number, v: number, period: number, seed: number): number {
  const x = fract(u) * period, y = fract(v) * period;
  const i = Math.floor(x), j = Math.floor(y);
  const fx = smooth(x - i), fy = smooth(y - j);
  const at = (a: number, b: number) => hash(((a % period) + period) % period, ((b % period) + period) % period, seed);
  const top = at(i, j) + (at(i + 1, j) - at(i, j)) * fx;
  const bottom = at(i, j + 1) + (at(i + 1, j + 1) - at(i, j + 1)) * fx;
  return top + (bottom - top) * fy;
}

/** Octaves of periodic noise, each twice as fine; turbulence folds each about its middle. */
export function fractal(u: number, v: number, period: number, levels: number, seed: number, turbulence = false): number {
  let total = 0, weight = 0, amplitude = 1;
  for (let level = 0; level < levels; level += 1) {
    let n = periodicNoise(u, v, period * 2 ** level, seed + level * 1013);
    if (turbulence) n = Math.abs(n * 2 - 1);
    total += n * amplitude;
    weight += amplitude;
    amplitude /= 2;
  }
  return total / weight;
}

export function patternOf(map: MaterialMap): Pattern {
  const p = map.params;
  switch (map.type) {
    case "checker": {
      const a = color(p, "color1"), b = color(p, "color2");
      // One tile holds two checks each way, as the classic Checker does at a tiling of 1.
      return (u, v) => ((Math.floor(fract(u) * 2) + Math.floor(fract(v) * 2)) % 2 === 0 ? a : b);
    }
    case "noise": {
      const a = color(p, "color1"), b = color(p, "color2");
      const period = Math.max(1, Math.round(100 / num(p, "size")));
      const kind = text(p, "kind"), levels = kind === "regular" ? 1 : num(p, "levels"), seed = num(p, "seed");
      return (u, v) => mix(a, b, fractal(u, v, period, levels, seed, kind === "turbulence"));
    }
    case "gradient": {
      const a = color(p, "color1"), b = color(p, "color2"), c = color(p, "color3");
      const middle = num(p, "position") / 100, radial = text(p, "shape") === "radial";
      return (u, v) => {
        const t = radial ? Math.min(1, Math.hypot(fract(u) - 0.5, fract(v) - 0.5) * 2) : fract(v);
        return t < middle ? mix(a, b, t / middle) : mix(b, c, (t - middle) / (1 - middle));
      };
    }
    case "bricks": {
      const brick = color(p, "brick"), mortar = color(p, "mortar");
      const rows = num(p, "rows"), columns = num(p, "columns"), joint = num(p, "mortar_width") / 100, variance = num(p, "variation") / 100;
      return (u, v) => {
        const row = Math.floor(fract(v) * rows);
        const across = fract(u) * columns + (row % 2) * 0.5;
        const column = Math.floor(across) % columns;
        // Joints are as wide across as along, whatever shape the bricks have.
        if (fract(fract(v) * rows) < joint || fract(across) < (joint * columns) / rows) return mortar;
        const shade = 1 + (hash(column, row, 7) - 0.5) * variance;
        return [brick[0] * shade, brick[1] * shade, brick[2] * shade];
      };
    }
    case "marble": {
      const base = color(p, "color1"), vein = color(p, "color2");
      const period = Math.max(1, Math.round(100 / num(p, "size"))), sharpness = 1 + 40 * (1 - num(p, "width") / 100), seed = num(p, "seed");
      return (u, v) => {
        const wave = Math.sin((fract(u) * period + fractal(u, v, period, 5, seed, true) * 3) * Math.PI);
        return mix(base, vein, (1 - Math.abs(wave)) ** sharpness);
      };
    }
    case "wood": {
      const light = color(p, "color1"), dark = color(p, "color2");
      const rings = num(p, "rings"), wobble = num(p, "noise") / 100, seed = num(p, "seed");
      return (u, v) => {
        // Grain runs along v; whole rings across the tile keep it seamless.
        const grain = fract((fract(u) + wobble * (fractal(u, v, 4, 4, seed) - 0.5)) * rings);
        return mix(light, dark, (0.5 - 0.5 * Math.cos(grain * Math.PI * 2)) ** 1.5);
      };
    }
    case "bitmap":
      return () => [128, 128, 128];
  }
}

/**
 * How a channel reads one level from each point of a map, 0 to 1: the channel of the picture `mono` names (its
 * brightness by default), inverted or not; below full amount blended over `from`, the level the material's own
 * parameter gives; and for Glossiness turned into roughness, one less the level, at least 0.03.
 */
export interface Levels {
  readonly mono?: MonoChannel;
  readonly invert?: boolean;
  readonly blend?: { readonly from: number; readonly amount: number };
  readonly rough?: boolean;
}

/** A pixel's level by `levels`, as a 0-255 channel. */
export function levelOf(r: number, g: number, b: number, a: number, levels: Levels): number {
  const mono = levels.mono ?? "intensity";
  let value = (mono === "red" ? r : mono === "green" ? g : mono === "blue" ? b : mono === "alpha" ? a : 0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
  if (levels.invert) value = 1 - value;
  if (levels.blend) value = levels.blend.from + (value - levels.blend.from) * levels.blend.amount;
  if (levels.rough) value = Math.max(0.03, 1 - value);
  return Math.min(255, Math.max(0, value * 255));
}

/**
 * The map's tile as RGBA pixels. Colour maps can be blended over a colour by an amount, as a material's
 * Diffuse Color map is over its diffuse colour; channels that read levels (Bump among them) get one level a
 * pixel in all three channels.
 */
export function bakeMap(map: MaterialMap, options: { size?: number; levels?: Levels; over?: { color: number; amount: number } } = {}): Uint8ClampedArray {
  const size = options.size ?? BAKE_SIZE;
  const pattern = patternOf(map);
  const under = options.over ? rgb(options.over.color) : undefined;
  const amount = options.over?.amount ?? 1;
  const out = new Uint8ClampedArray(size * size * 4);
  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      let value = pattern((x + 0.5) / size, (y + 0.5) / size);
      if (options.levels) {
        const light = levelOf(value[0], value[1], value[2], 255, options.levels);
        value = [light, light, light];
      } else if (under) {
        value = mix(under, value, amount);
      }
      const at = (y * size + x) * 4;
      out[at] = value[0]; out[at + 1] = value[1]; out[at + 2] = value[2]; out[at + 3] = 255;
    }
  }
  return out;
}
