/**
 * Presets: Render Setup's quality levels, which fill the settings that trade time for quality, and the Material
 * Editor's ready-made materials, which fill a sample slot. A preset sets every value it names and leaves the
 * material's others at their defaults; its maps are procedural, so presets need no pictures.
 */
import { defaults, type ParamValues } from "../geometry/objects/params";
import { newMap, type MapSlot, type MapType, type MaterialMap } from "../textures/maps";
import { MATERIAL_PARAMS, type Material } from "./materials";
import type { Renderer, RenderSettings } from "./scene";

export const QUALITY_LEVELS = ["draft", "low", "medium", "high", "extra_high"] as const;
export type QualityLevel = (typeof QUALITY_LEVELS)[number];
export const QUALITY_LABELS: Readonly<Record<QualityLevel, string>> = { draft: "Draft", low: "Low", medium: "Medium", high: "High", extra_high: "Extra High" };
type Quality = Pick<RenderSettings, "samples" | "noiseThreshold" | "bounces" | "denoise" | "antialias" | "occlusion" | "shadowQuality">;
/**
 * Medium is how a new scene renders. The Path Tracer's levels are told by how little noise they leave, each
 * pixel refining until its noise is below the threshold, with samples enough that few stop for want of them.
 */
export const QUALITY: Readonly<Record<QualityLevel, Quality>> = {
  draft: { samples: 64, noiseThreshold: 0.08, bounces: 3, denoise: true, antialias: false, occlusion: false, shadowQuality: 0.5 },
  low: { samples: 256, noiseThreshold: 0.04, bounces: 5, denoise: true, antialias: true, occlusion: false, shadowQuality: 0.5 },
  medium: { samples: 1024, noiseThreshold: 0.02, bounces: 8, denoise: true, antialias: true, occlusion: true, shadowQuality: 1 },
  high: { samples: 4096, noiseThreshold: 0.01, bounces: 12, denoise: true, antialias: true, occlusion: true, shadowQuality: 2 },
  extra_high: { samples: 16384, noiseThreshold: 0.005, bounces: 16, denoise: true, antialias: true, occlusion: true, shadowQuality: 4 },
};
/** The settings each renderer's quality is told by. */
const TOLD_BY: Readonly<Record<Renderer, readonly (keyof Quality)[]>> = {
  scanline: ["antialias", "occlusion", "shadowQuality"], path_tracer: ["samples", "noiseThreshold", "bounces", "denoise"],
};

/** The level whose settings the renderer's all match, or undefined for settings of one's own (Custom). */
export function qualityOf(settings: Pick<RenderSettings, keyof Quality | "renderer">): QualityLevel | undefined {
  return QUALITY_LEVELS.find((level) => TOLD_BY[settings.renderer].every((key) => settings[key] === QUALITY[level][key]));
}

export interface MaterialPreset {
  readonly name: string;
  readonly params: ParamValues;
  readonly maps?: Readonly<Partial<Record<MapSlot, { readonly type: MapType; readonly params?: ParamValues }>>>;
}

/**
 * Glass and liquids, metals, paints and plastics, then stone, ceramics, wood and cloth. Metals take their colour
 * from what they reflect head on; polished ones also mirror the other objects in scanline renders (Reflection).
 */
export const MATERIAL_PRESETS: readonly MaterialPreset[] = [
  { name: "Clear Glass", params: { diffuse: "#f2f2f2", specular_level: 100, glossiness: 100, refraction: 100, ior: 1.52 } },
  { name: "Frosted Glass", params: { diffuse: "#f2f2f2", specular_level: 100, glossiness: 62, refraction: 100, ior: 1.52 } },
  { name: "Water", params: { diffuse: "#f2f2f2", specular_level: 100, glossiness: 100, refraction: 100, ior: 1.33, absorption_color: "#9fd6e0", absorption_depth: 200 } },
  { name: "Diamond", params: { diffuse: "#f8f8f8", specular_level: 100, glossiness: 100, refraction: 100, ior: 2.33 } },
  { name: "Chrome", params: { diffuse: "#c4c5c5", specular_level: 100, glossiness: 96, metalness: 100, reflection: 100 } },
  { name: "Mirror", params: { diffuse: "#fcfaf5", specular_level: 100, glossiness: 100, metalness: 100, reflection: 100 } },
  { name: "Gold", params: { diffuse: "#ffe29d", specular_level: 100, glossiness: 86, metalness: 100, reflection: 100 } },
  { name: "Copper", params: { diffuse: "#fad1c2", specular_level: 100, glossiness: 80, metalness: 100, reflection: 100 } },
  {
    // Streaks of rougher and smoother metal along U, without bumps that would flicker finer than pixels.
    name: "Brushed Aluminium", params: { diffuse: "#f5f6f7", specular_level: 100, metalness: 100 },
    maps: { glossiness: { type: "noise", params: { color1: "#909090", color2: "#d0d0d0", kind: "regular", size: 10, u_tile: 1, v_tile: 30 } } },
  },
  { name: "Car Paint", params: { diffuse: "#8a1018", specular_level: 100, glossiness: 55, metalness: 40, coat: 100, coat_glossiness: 98 } },
  { name: "Glossy Plastic", params: { diffuse: "#c42222", specular_level: 50, glossiness: 86 } },
  { name: "Matte Plastic", params: { diffuse: "#2f5fb3", specular_level: 30, glossiness: 30 } },
  { name: "Rubber", params: { diffuse: "#202020", specular_level: 25, glossiness: 20 } },
  { name: "Wall Paint", params: { diffuse: "#e8e4dc", specular_level: 20, glossiness: 15 } },
  { name: "Glazed Ceramic", params: { diffuse: "#f0ede6", specular_level: 50, glossiness: 55, coat: 100, coat_glossiness: 97 } },
  { name: "Polished Marble", params: { diffuse: "#ffffff", specular_level: 60, glossiness: 70, coat: 100, coat_glossiness: 95 }, maps: { diffuse: { type: "marble" } } },
  {
    name: "Varnished Wood", params: { diffuse: "#ffffff", specular_level: 40, glossiness: 40, coat: 80, coat_glossiness: 90, bump_amount: 4 },
    maps: { diffuse: { type: "wood" }, bump: { type: "wood" } },
  },
  {
    name: "Concrete", params: { diffuse: "#ffffff", specular_level: 20, glossiness: 10, bump_amount: 10 },
    maps: {
      diffuse: { type: "noise", params: { color1: "#8c8b86", color2: "#b9b7b0", size: 8, levels: 6 } },
      bump: { type: "noise", params: { size: 4, levels: 6, seed: 3 } },
    },
  },
  {
    name: "Brick", params: { diffuse: "#ffffff", specular_level: 20, glossiness: 15, bump_amount: 20 },
    maps: { diffuse: { type: "bricks" }, bump: { type: "bricks", params: { brick: "#ffffff", mortar: "#000000", variation: 0 } } },
  },
  { name: "Velvet", params: { diffuse: "#5a0f2e", specular_level: 0, glossiness: 0, sheen: 100, sheen_color: "#e889b8", sheen_glossiness: 40 } },
];

/** The preset as a material: its values over the defaults and its maps, under `id` and `name`. */
export function presetMaterial(preset: MaterialPreset, id = "preset", name = preset.name): Material {
  const maps = Object.fromEntries(Object.entries(preset.maps ?? {}).map(([slot, { type, params }]): [string, MaterialMap] => {
    const map = newMap(type);
    return [slot, { ...map, params: { ...map.params, ...params } }];
  }));
  return { id, name, params: { ...defaults(MATERIAL_PARAMS), ...preset.params }, ...(Object.keys(maps).length ? { maps } : {}), extraParams: {}, extra: {} };
}
