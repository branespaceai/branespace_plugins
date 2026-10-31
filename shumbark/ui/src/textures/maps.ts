/**
 * Material maps: what fills a material's channels, from Diffuse Color to Normal. A map is a bitmap (a picture the
 * scene file carries) or one of the procedural textures, each with its classic parameters and its U and V tiling.
 * A scene file stores a map as its type, its parameters and, for bitmaps, the picture's name, type and digest.
 */
import { amount, choice, color, count, flag, readParams, ParamError, type ParamSpec, type ParamValues } from "../geometry/objects/params";
import { imageName, isImageType, type MapImage } from "./images";

export const MAP_TYPES = ["bitmap", "checker", "noise", "gradient", "bricks", "marble", "wood"] as const;
export type MapType = (typeof MAP_TYPES)[number];
export const MAP_LABELS: Readonly<Record<MapType, string>> = {
  bitmap: "Bitmap", checker: "Checker", noise: "Noise", gradient: "Gradient", bricks: "Bricks", marble: "Marble", wood: "Wood",
};
export const isMapType = (value: unknown): value is MapType => typeof value === "string" && (MAP_TYPES as readonly string[]).includes(value);

/** The channels a material's maps fill, in the order the Maps rollout lists them. */
export const MAP_SLOTS = ["diffuse", "glossiness", "metalness", "self_illumination", "opacity", "bump", "normal"] as const;
export type MapSlot = (typeof MAP_SLOTS)[number];
export const SLOT_LABELS: Readonly<Record<MapSlot, string>> = {
  diffuse: "Diffuse Color", glossiness: "Glossiness", metalness: "Metalness", self_illumination: "Self-Illumination", opacity: "Opacity", bump: "Bump",
  normal: "Normal",
};
/**
 * The channels that read one level at each point rather than a colour: the map's brightness, or the channel of
 * its picture a bitmap's Mono Channel names, inverted if it says so.
 */
export const LEVEL_SLOTS: ReadonlySet<MapSlot> = new Set(["glossiness", "metalness", "opacity", "bump"]);
/** The bitmap parameters only those channels use. */
export const LEVEL_PARAMS: ReadonlySet<string> = new Set(["mono", "invert"]);
export const MONO_CHANNELS = ["intensity", "red", "green", "blue", "alpha"] as const;
export type MonoChannel = (typeof MONO_CHANNELS)[number];
/** The map types a channel takes: a Normal map's picture holds directions, which only a bitmap can carry. */
export const slotTypes = (slot: MapSlot): readonly MapType[] => (slot === "normal" ? ["bitmap"] : MAP_TYPES);

const tiling = (u: number, v = u): ParamSpec[] => [amount("u_tile", "U Tile", u, 0.001, 10000), amount("v_tile", "V Tile", v, 0.001, 10000)];

export const MAP_PARAMS: Readonly<Record<MapType, readonly ParamSpec[]>> = {
  bitmap: [
    ...tiling(1),
    choice("mono", "Mono Channel", [["intensity", "RGB"], ["red", "Red"], ["green", "Green"], ["blue", "Blue"], ["alpha", "Alpha"]], "intensity"),
    flag("invert", "Invert", false),
  ],
  checker: [color("color1", "Color 1", "#1e1e1e"), color("color2", "Color 2", "#e6e6e6"), ...tiling(4)],
  noise: [
    color("color1", "Color 1", "#1e1e1e"), color("color2", "Color 2", "#e6e6e6"),
    choice("kind", "Noise Type", [["regular", "Regular"], ["fractal", "Fractal"], ["turbulence", "Turbulence"]], "fractal"),
    amount("size", "Size", 25, 1, 100), count("levels", "Levels", 4, 1, 8), count("seed", "Seed", 0, 0, 9999), ...tiling(1),
  ],
  gradient: [
    color("color1", "Color 1", "#000000"), color("color2", "Color 2", "#808080"), color("color3", "Color 3", "#ffffff"),
    amount("position", "Color 2 Position", 50, 1, 99), choice("shape", "Gradient Type", [["linear", "Linear"], ["radial", "Radial"]], "linear"), ...tiling(1),
  ],
  bricks: [
    color("brick", "Brick Color", "#9c4a2e"), color("mortar", "Mortar Color", "#cfc9bd"), count("rows", "Rows", 8, 1, 64),
    count("columns", "Columns", 4, 1, 64), amount("mortar_width", "Mortar (%)", 6, 0, 30), amount("variation", "Color Variance (%)", 15, 0, 100), ...tiling(1),
  ],
  marble: [
    color("color1", "Base Color", "#e8e3d6"), color("color2", "Vein Color", "#4f4f55"), amount("size", "Size", 30, 1, 100),
    amount("width", "Vein Width", 25, 1, 100), count("seed", "Seed", 0, 0, 9999), ...tiling(1),
  ],
  wood: [
    color("color1", "Color 1", "#c48a4d"), color("color2", "Color 2", "#6e3f1d"), count("rings", "Grain Density", 12, 1, 64),
    amount("noise", "Grain Noise", 35, 0, 100), count("seed", "Seed", 0, 0, 9999), ...tiling(1),
  ],
};

export interface MaterialMap {
  readonly type: MapType;
  readonly params: ParamValues;
  /** A bitmap's picture; a bitmap without one shows nothing. */
  readonly image?: MapImage;
  readonly extraParams: Readonly<Record<string, unknown>>;
  /** Fields from a newer release, written back unchanged. */
  readonly extra: Readonly<Record<string, unknown>>;
}

export class MapError extends Error {}

const DIGEST = /^[0-9a-f]{64}$/;
const KNOWN = new Set(["type", "params", "image"]);

/** Reads a map; `images` holds the scene file's pictures by digest. */
export function mapFromJson(value: unknown, what: string, images: ReadonlyMap<string, Uint8Array> = new Map()): MaterialMap {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new MapError(`${what} is malformed.`);
  const item = value as Record<string, unknown>;
  if (!isMapType(item.type)) throw new MapError(`${what} has an unknown type.`);
  const stored = item.params ?? {};
  if (stored === null || typeof stored !== "object" || Array.isArray(stored)) throw new MapError(`${what} has malformed parameters.`);
  let read;
  try {
    read = readParams(MAP_PARAMS[item.type], stored as Record<string, unknown>);
  } catch (error) {
    throw new MapError(`${what}: ${error instanceof ParamError ? error.message : "invalid parameters."}`);
  }
  const extra = Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key)));
  const map = { type: item.type, params: read.params, extraParams: read.extra, extra };
  if (item.image === undefined) return map;
  if (item.type !== "bitmap") throw new MapError(`${what} is not a bitmap but names a picture.`);
  return { ...map, image: imageFromJson(item.image, what, images) };
}

function imageFromJson(value: unknown, what: string, images: ReadonlyMap<string, Uint8Array>): MapImage {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new MapError(`${what} names its picture in a malformed way.`);
  const item = value as Record<string, unknown>;
  if (typeof item.name !== "string" || imageName(item.name) !== item.name) throw new MapError(`${what} has a picture with an invalid name.`);
  if (!isImageType(item.media_type)) throw new MapError(`${what} has a picture of an unknown type.`);
  if (typeof item.sha256 !== "string" || !DIGEST.test(item.sha256)) throw new MapError(`${what} has a picture with an invalid digest.`);
  const bytes = images.get(item.sha256);
  return { name: item.name, mediaType: item.media_type, sha256: item.sha256, ...(bytes ? { bytes } : {}) };
}

export function mapToJson(map: MaterialMap): Record<string, unknown> {
  const image = map.image ? { image: { name: map.image.name, media_type: map.image.mediaType, sha256: map.image.sha256 } } : {};
  return { ...map.extra, type: map.type, params: { ...map.extraParams, ...map.params }, ...image };
}

/** A new map of a type with its default parameters. */
export function newMap(type: MapType): MaterialMap {
  return { type, params: Object.fromEntries(MAP_PARAMS[type].map((spec) => [spec.key, spec.default])), extraParams: {}, extra: {} };
}
