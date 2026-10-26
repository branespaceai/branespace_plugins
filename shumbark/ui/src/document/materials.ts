/**
 * Materials: one physically based model edited with the classic Standard controls (Diffuse, Specular Level,
 * Glossiness, Self-Illumination, Opacity) plus Metalness, Reflection, Refraction and an index of refraction,
 * and maps for the Diffuse Color and Bump channels. The scene keeps a library; objects name a material.
 */
import { amount, color, hex, num, readParams, ParamError, type ParamSpec, type ParamValue, type ParamValues } from "../geometry/objects/params";
import type { MapImage } from "../textures/images";
import { isMapType, MAP_SLOTS, MapError, mapFromJson, mapToJson, type MapSlot, type MaterialMap } from "../textures/maps";

export interface Material {
  /** Unique in the scene: mat1, mat2, ... */
  readonly id: string;
  readonly name: string;
  readonly params: ParamValues;
  /** The maps filling its channels; absent means none. */
  readonly maps?: Readonly<Partial<Record<MapSlot, MaterialMap>>>;
  readonly extraParams: Readonly<Record<string, unknown>>;
  /** Maps from a newer release, written back unchanged. */
  readonly extraMaps?: Readonly<Record<string, unknown>>;
  readonly extra: Readonly<Record<string, unknown>>;
}

/** The Basic Parameters rollout. */
export const BASIC_PARAMS: readonly ParamSpec[] = [
  color("diffuse", "Diffuse", "#969696"),
  amount("specular_level", "Specular Level", 30, 0, 100),
  amount("glossiness", "Glossiness", 30, 0, 100),
  amount("self_illumination", "Self-Illumination", 0, 0, 100),
  amount("opacity", "Opacity", 100, 0, 100),
  amount("metalness", "Metalness", 0, 0, 100),
];
/** Reflection makes the surface mirror-like; refraction makes it clear glass bending what is behind it by the IOR. */
export const OPTICS_PARAMS: readonly ParamSpec[] = [
  amount("reflection", "Reflection", 0, 0, 100),
  amount("refraction", "Refraction", 0, 0, 100),
  amount("ior", "Index of Refraction", 1.5, 1, 2.33),
];
/** How strongly each channel's map shows. */
export const MAP_AMOUNTS: Readonly<Record<MapSlot, ReturnType<typeof amount>>> = {
  diffuse: amount("diffuse_amount", "Diffuse Color Amount", 100, 0, 100),
  bump: amount("bump_amount", "Bump Amount", 30, 0, 100),
};
export const MATERIAL_PARAMS: readonly ParamSpec[] = [...BASIC_PARAMS, ...OPTICS_PARAMS, ...MAP_SLOTS.map((slot) => MAP_AMOUNTS[slot])];
export const MAX_MATERIALS = 10000;

export class MaterialError extends Error {}

const ID = /^[A-Za-z0-9_-]{1,40}$/;
const KNOWN = new Set(["id", "name", "params", "maps"]);

/** Reads a material; `images` holds the scene file's pictures by digest. */
export function materialFromJson(value: unknown, images: ReadonlyMap<string, Uint8Array> = new Map()): Material {
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new MaterialError("A material is malformed.");
  const item = value as Record<string, unknown>;
  if (typeof item.id !== "string" || !ID.test(item.id)) throw new MaterialError("A material has no valid id.");
  const name = typeof item.name === "string" ? item.name : "";
  if (name.trim() === "" || name.length > 120 || /[\u0000-\u001f\u007f]/.test(name)) throw new MaterialError(`Material ${item.id} has an invalid name.`);
  const stored = item.params === undefined ? {} : item.params;
  if (stored === null || typeof stored !== "object" || Array.isArray(stored)) throw new MaterialError(`Material ${name} has malformed parameters.`);
  let read;
  try {
    read = readParams(MATERIAL_PARAMS, stored as Record<string, unknown>);
  } catch (error) {
    throw new MaterialError(`${name}: ${error instanceof ParamError ? error.message : "invalid parameters."}`);
  }
  const { maps, extraMaps } = mapsFromJson(item.maps, name, images);
  return {
    id: item.id, name, params: read.params, extraParams: read.extra, extra: Object.fromEntries(Object.entries(item).filter(([key]) => !KNOWN.has(key))),
    ...(Object.keys(maps).length ? { maps } : {}), ...(Object.keys(extraMaps).length ? { extraMaps } : {}),
  };
}

/** Known channels with known map types are read strictly; anything else is kept for a newer release. */
function mapsFromJson(value: unknown, name: string, images: ReadonlyMap<string, Uint8Array>): { maps: Partial<Record<MapSlot, MaterialMap>>; extraMaps: Record<string, unknown> } {
  const maps: Partial<Record<MapSlot, MaterialMap>> = {};
  const extraMaps: Record<string, unknown> = {};
  if (value === undefined) return { maps, extraMaps };
  if (value === null || typeof value !== "object" || Array.isArray(value)) throw new MaterialError(`Material ${name} has malformed maps.`);
  for (const [slot, entry] of Object.entries(value)) {
    const known = (MAP_SLOTS as readonly string[]).includes(slot);
    const type = entry !== null && typeof entry === "object" ? (entry as Record<string, unknown>).type : undefined;
    if (!known || !isMapType(type)) { extraMaps[slot] = entry; continue; }
    try {
      maps[slot as MapSlot] = mapFromJson(entry, `The ${slot} map of ${name}`, images);
    } catch (error) {
      throw new MaterialError(error instanceof MapError ? error.message : `The ${slot} map of ${name} is malformed.`);
    }
  }
  return { maps, extraMaps };
}

export function materialToJson(material: Material): Record<string, unknown> {
  const maps = { ...material.extraMaps, ...Object.fromEntries(Object.entries(material.maps ?? {}).map(([slot, map]) => [slot, mapToJson(map)])) };
  return {
    ...material.extra, id: material.id, name: material.name, params: { ...material.extraParams, ...material.params },
    ...(Object.keys(maps).length ? { maps } : {}),
  };
}

/** The material with `map` in a channel, or with the channel empty. */
export function withMap(material: Material, slot: MapSlot, map: MaterialMap | undefined): Material {
  if (material.maps?.[slot] === map) return material;
  const { [slot]: _, ...others } = material.maps ?? {};
  const maps = map ? { ...others, [slot]: map } : others;
  const { maps: __, ...rest } = material;
  return Object.keys(maps).length ? { ...rest, maps } : rest;
}

/** The material with a parameter of a channel's map changed; without a map there it stays as it is. */
export function withMapParam(material: Material, slot: MapSlot, key: string, value: ParamValue): Material {
  const map = material.maps?.[slot];
  return !map || map.params[key] === value ? material : withMap(material, slot, { ...map, params: { ...map.params, [key]: value } });
}

/** The pictures a library's bitmaps show that a scene file can carry, each once. */
export function libraryImages(materials: readonly Material[]): MapImage[] {
  const seen = new Map<string, MapImage>();
  for (const material of materials) {
    for (const map of Object.values(material.maps ?? {})) if (map.image?.bytes && !seen.has(map.image.sha256)) seen.set(map.image.sha256, map.image);
  }
  return [...seen.values()];
}

export function nextMaterialId(materials: readonly Pick<Material, "id">[]): string {
  let highest = 0;
  for (const material of materials) {
    const match = /^mat(\d+)$/.exec(material.id);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `mat${highest + 1}`;
}

/** The next free "Material #n" name among `names`. */
export function nextMaterialName(names: readonly string[]): string {
  let highest = 0;
  for (const name of names) {
    const match = /^Material #(\d+)$/.exec(name);
    if (match) highest = Math.max(highest, Number(match[1]));
  }
  return `Material #${highest + 1}`;
}

/** The physically based values both renderers use. */
export interface Physical {
  readonly color: number;
  readonly roughness: number;
  readonly metalness: number;
  readonly specularIntensity: number;
  /** Self-illumination as a share of the diffuse colour, 0 to 1. */
  readonly emissive: number;
  readonly opacity: number;
  /** Mirror-like reflection, 0 to 1. */
  readonly reflection: number;
  /** Clear, bending transmission, 0 to 1, and its index of refraction. */
  readonly refraction: number;
  readonly ior: number;
}

export function physical(params: ParamValues): Physical {
  return {
    color: hex(params, "diffuse"),
    // Glossy surfaces have low roughness; fully rough surfaces never look metallic-sharp.
    roughness: Math.min(1, Math.max(0.03, 1 - num(params, "glossiness") / 100)),
    metalness: num(params, "metalness") / 100,
    specularIntensity: num(params, "specular_level") / 100,
    emissive: num(params, "self_illumination") / 100,
    opacity: num(params, "opacity") / 100,
    reflection: num(params, "reflection") / 100,
    refraction: num(params, "refraction") / 100,
    ior: num(params, "ior") || 1.5,
  };
}
