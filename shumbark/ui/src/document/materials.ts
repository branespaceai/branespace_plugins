/**
 * Materials: one physically based model edited with the classic Standard controls (Diffuse, Specular Level,
 * Glossiness, Self-Illumination, Opacity) plus Metalness, Reflection, Refraction with an index of refraction
 * and absorption, a clear coat and sheen, and maps for its channels from Diffuse Color to Normal. The scene
 * keeps a library; objects name a material.
 * A Multi/Sub-Object material instead names a sub-material per material ID: faces show the one their ID picks.
 */
import { amount, color, flag, hex, num, readParams, ParamError, type ParamSpec, type ParamValue, type ParamValues } from "../geometry/objects/params";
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
  /**
   * A Multi/Sub-Object material's sub-materials, for material IDs 1, 2, ... in order; a face whose ID is past
   * the last wraps round, as in the classic editor. Each names a library material, or none (the wire colour).
   */
  readonly subs?: readonly SubMaterial[];
}

export interface SubMaterial { readonly name: string; readonly material?: string }
export const MAX_SUB_MATERIALS = 1000;
export const DEFAULT_SUB_COUNT = 4;

/** The Basic Parameters rollout. */
export const BASIC_PARAMS: readonly ParamSpec[] = [
  color("diffuse", "Diffuse", "#969696"),
  amount("specular_level", "Specular Level", 30, 0, 100),
  amount("glossiness", "Glossiness", 30, 0, 100),
  amount("self_illumination", "Self-Illumination", 0, 0, 100),
  amount("opacity", "Opacity", 100, 0, 100),
  amount("metalness", "Metalness", 0, 0, 100),
];
/**
 * Reflection makes the surface mirror-like; refraction makes it clear glass bending what is behind it by the IOR,
 * light inside it turning to the Absorption Color after the Absorption Depth in scene units (0 for none).
 */
export const OPTICS_PARAMS: readonly ParamSpec[] = [
  amount("reflection", "Reflection", 0, 0, 100),
  amount("refraction", "Refraction", 0, 0, 100),
  amount("ior", "Index of Refraction", 1.5, 1, 2.33),
  color("absorption_color", "Absorption Color", "#ffffff"),
  amount("absorption_depth", "Absorption Depth", 0, 0, 1e6),
];
/** A clear coat over the surface, as varnish or lacquer is; sheen, a fabric's soft light at grazing angles. */
export const COAT_PARAMS: readonly ParamSpec[] = [
  amount("coat", "Coat", 0, 0, 100),
  amount("coat_glossiness", "Coat Glossiness", 90, 0, 100),
  amount("sheen", "Sheen", 0, 0, 100),
  color("sheen_color", "Sheen Color", "#ffffff"),
  amount("sheen_glossiness", "Sheen Glossiness", 50, 0, 100),
];
/** How strongly each channel's map shows. */
export const MAP_AMOUNTS: Readonly<Record<MapSlot, ParamSpec>> = {
  diffuse: amount("diffuse_amount", "Diffuse Color Amount", 100, 0, 100),
  glossiness: amount("glossiness_amount", "Glossiness Amount", 100, 0, 100),
  metalness: amount("metalness_amount", "Metalness Amount", 100, 0, 100),
  self_illumination: amount("self_illumination_amount", "Self-Illumination Amount", 100, 0, 100),
  opacity: amount("opacity_amount", "Opacity Amount", 100, 0, 100),
  bump: amount("bump_amount", "Bump Amount", 30, 0, 100),
  normal: amount("normal_amount", "Normal Amount", 100, 0, 100),
};
/** Some tools make Normal maps whose green points down. */
export const NORMAL_FLIP = flag("normal_flip_green", "Flip Green (Y)", false);
export const MATERIAL_PARAMS: readonly ParamSpec[] = [
  ...BASIC_PARAMS, ...OPTICS_PARAMS, ...COAT_PARAMS, ...MAP_SLOTS.map((slot) => MAP_AMOUNTS[slot]), NORMAL_FLIP,
];
export const MAX_MATERIALS = 10000;

export class MaterialError extends Error {}

const ID = /^[A-Za-z0-9_-]{1,40}$/;
const KNOWN = new Set(["id", "name", "params", "maps", "subs"]);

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
    ...(Object.keys(maps).length ? { maps } : {}), ...(Object.keys(extraMaps).length ? { extraMaps } : {}), ...subsFromJson(item.subs, item.id, name),
  };
}

function subsFromJson(value: unknown, id: string, name: string): { subs?: readonly SubMaterial[] } {
  if (value === undefined) return {};
  const valid = Array.isArray(value) && value.length >= 1 && value.length <= MAX_SUB_MATERIALS && value.every((sub) => sub !== null && typeof sub === "object"
    && typeof sub.name === "string" && sub.name.length <= 120 && (sub.material === undefined || (typeof sub.material === "string" && ID.test(sub.material))));
  if (!valid) throw new MaterialError(`The sub-materials of ${name} are malformed.`);
  // A sub-material naming its own Multi/Sub-Object could never draw: it reads as none.
  return { subs: (value as SubMaterial[]).map((sub) => ({ name: sub.name, ...(sub.material && sub.material !== id ? { material: sub.material } : {}) })) };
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
    ...(material.subs ? { subs: material.subs.map((sub) => ({ name: sub.name, ...(sub.material ? { material: sub.material } : {}) })) } : {}),
  };
}

/**
 * What each slot of an object's material shows: the material itself for a plain one (or none), and for a
 * Multi/Sub-Object one each sub-material, undefined where it names none (or names another Multi/Sub-Object).
 */
export function materialLooks(material: Material | undefined, library: ReadonlyMap<string, Material>): readonly (Material | undefined)[] {
  if (!material?.subs) return [material];
  return material.subs.map((sub) => {
    const found = sub.material === undefined ? undefined : library.get(sub.material);
    return found && !found.subs ? found : undefined;
  });
}

/** The slot a face of material ID `id` shows among `count` looks. */
export const lookSlot = (id: number, count: number): number => (count <= 1 ? 0 : (id - 1) % count);

/** The library materials a material names, itself first: a Multi/Sub-Object's sub-materials are kept with it. */
export const namedMaterials = (material: Material): string[] => [material.id, ...(material.subs ?? []).flatMap((sub) => (sub.material ? [sub.material] : []))];

/** The material as a Multi/Sub-Object of `count` sub-materials (keeping those it had), or back to a plain one. */
export function withSubCount(material: Material, count: number | undefined): Material {
  if (count === undefined) { const { subs: _, ...rest } = material; return rest; }
  const old = material.subs ?? [];
  const subs = Array.from({ length: Math.min(MAX_SUB_MATERIALS, Math.max(1, Math.round(count))) }, (_, index) => old[index] ?? { name: "" });
  return { ...material, subs };
}

/** The material with sub-material `index` naming library material `id`, or none. */
export function withSub(material: Material, index: number, id: string | undefined): Material {
  if (!material.subs?.[index]) return material;
  const subs = material.subs.map((sub, at) => (at === index ? { name: sub.name, ...(id ? { material: id } : {}) } : sub));
  return { ...material, subs };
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
  /** The colour light inside turns to after this many scene units, 0 for none. */
  readonly absorptionColor: number;
  readonly absorptionDepth: number;
  /** A clear coat, 0 to 1, and its roughness. */
  readonly coat: number;
  readonly coatRoughness: number;
  /** Sheen, 0 to 1, in its colour at its roughness. */
  readonly sheen: number;
  readonly sheenColor: number;
  readonly sheenRoughness: number;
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
    absorptionColor: hex(params, "absorption_color"), absorptionDepth: num(params, "absorption_depth"),
    coat: num(params, "coat") / 100, coatRoughness: Math.min(1, Math.max(0.03, 1 - num(params, "coat_glossiness") / 100)),
    // three.js keeps sheen at least this rough.
    sheen: num(params, "sheen") / 100, sheenColor: hex(params, "sheen_color"), sheenRoughness: Math.min(1, Math.max(0.07, 1 - num(params, "sheen_glossiness") / 100)),
  };
}
