/** Effect, transition and title vocabulary. Every parameter is an integer so documents cross the bridge unchanged. */
export type EffectType = "color" | "grayscale" | "sepia" | "invert" | "blur" | "sharpen" | "vignette" | "pixelate" | "chroma_key";
export interface EffectParameter { key: string; label: string; min: number; max: number; step: number; default: number; unit?: string }
export interface EffectDefinition { label: string; summary: string; params: EffectParameter[] }

export const EFFECT_CATALOG: Record<EffectType, EffectDefinition> = {
  color: { label: "Color correction", summary: "Brightness, contrast, saturation and hue.", params: [
    { key: "brightness_milli", label: "Brightness", min: -1000, max: 1000, step: 10, default: 0 },
    { key: "contrast_milli", label: "Contrast", min: 0, max: 3000, step: 10, default: 1000 },
    { key: "saturation_milli", label: "Saturation", min: 0, max: 3000, step: 10, default: 1000 },
    { key: "hue_millideg", label: "Hue", min: -180_000, max: 180_000, step: 1000, default: 0, unit: "deg" },
  ] },
  grayscale: { label: "Black and white", summary: "Removes colour.", params: [{ key: "amount_milli", label: "Amount", min: 0, max: 1000, step: 10, default: 1000 }] },
  sepia: { label: "Sepia", summary: "Warm monochrome tint.", params: [{ key: "amount_milli", label: "Amount", min: 0, max: 1000, step: 10, default: 1000 }] },
  invert: { label: "Invert", summary: "Negative image.", params: [{ key: "amount_milli", label: "Amount", min: 0, max: 1000, step: 10, default: 1000 }] },
  blur: { label: "Gaussian blur", summary: "Softens the image.", params: [{ key: "radius_px", label: "Radius", min: 0, max: 60, step: 1, default: 8, unit: "px" }] },
  sharpen: { label: "Sharpen", summary: "Unsharp mask.", params: [{ key: "amount_milli", label: "Amount", min: 0, max: 2000, step: 10, default: 500 }] },
  vignette: { label: "Vignette", summary: "Darkens the edges.", params: [
    { key: "amount_milli", label: "Amount", min: 0, max: 1000, step: 10, default: 500 },
    { key: "softness_milli", label: "Softness", min: 0, max: 1000, step: 10, default: 500 },
  ] },
  pixelate: { label: "Pixelate", summary: "Mosaic blocks.", params: [{ key: "size_px", label: "Block size", min: 2, max: 200, step: 1, default: 12, unit: "px" }] },
  chroma_key: { label: "Chroma key", summary: "Makes a colour transparent.", params: [
    { key: "red", label: "Key red", min: 0, max: 255, step: 1, default: 0 },
    { key: "green", label: "Key green", min: 0, max: 255, step: 1, default: 255 },
    { key: "blue", label: "Key blue", min: 0, max: 255, step: 1, default: 0 },
    { key: "similarity_milli", label: "Similarity", min: 0, max: 1000, step: 10, default: 400 },
    { key: "smoothness_milli", label: "Smoothness", min: 0, max: 1000, step: 10, default: 100 },
  ] },
};
export const EFFECT_TYPES = Object.keys(EFFECT_CATALOG) as EffectType[];

export type TransitionType = "cross_dissolve" | "dip_to_black" | "wipe_left" | "wipe_right" | "slide_left" | "slide_right";
export const TRANSITION_LABELS: Record<TransitionType, string> = {
  cross_dissolve: "Cross dissolve", dip_to_black: "Dip to black", wipe_left: "Wipe left", wipe_right: "Wipe right",
  slide_left: "Slide left", slide_right: "Slide right",
};
export const TRANSITION_TYPES = Object.keys(TRANSITION_LABELS) as TransitionType[];

export interface TitleSpec {
  text: string;
  font_px: number;
  color: string;
  background: string | null;
  align: "left" | "center" | "right";
  y_milli: number;
  weight: "normal" | "bold";
}
export const DEFAULT_TITLE: TitleSpec = { text: "Title", font_px: 96, color: "#ffffff", background: null, align: "center", y_milli: 500, weight: "bold" };
export const HEX_COLOR = /^#[0-9a-f]{6}$/i;

export function defaultParams(type: EffectType): Record<string, number> {
  return Object.fromEntries(EFFECT_CATALOG[type].params.map((parameter) => [parameter.key, parameter.default]));
}
export function clampParams(type: EffectType, params: Record<string, number>): Record<string, number> {
  const output: Record<string, number> = {};
  for (const parameter of EFFECT_CATALOG[type].params) {
    const raw = params[parameter.key];
    const value = typeof raw === "number" && Number.isFinite(raw) ? Math.round(raw) : parameter.default;
    output[parameter.key] = Math.max(parameter.min, Math.min(parameter.max, value));
  }
  return output;
}
