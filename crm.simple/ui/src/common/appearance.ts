import { applyTheme, themeDefaults, type ThemeAppearance } from "@brane-uikit";
export function validateAppearance(value: unknown): ThemeAppearance {
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new TypeError("Invalid appearance.");
  const item = value as Record<string, unknown>;
  if (Object.keys(item).sort().join() !== "density,glass,motion,roundness,schema_version,skin" || item.schema_version !== 1 ||
      (typeof item.skin !== "string" || !["lunar", "pearl", "eclipse"].includes(item.skin)) || (typeof item.density !== "string" || !["compact", "comfortable"].includes(item.density)) ||
      (typeof item.motion !== "string" || !["system", "reduced"].includes(item.motion)) || typeof item.glass !== "boolean" ||
      typeof item.roundness !== "number" || !Number.isFinite(item.roundness) || item.roundness < 20 || item.roundness > 140) throw new TypeError("Invalid appearance.");
  return item as unknown as ThemeAppearance;
}
export function applyAppearance(value: ThemeAppearance): void { applyTheme(document.documentElement, value); }
export function applyDefaultAppearance(): void {
  applyAppearance({ ...themeDefaults, skin: window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "lunar" : "pearl" });
}
